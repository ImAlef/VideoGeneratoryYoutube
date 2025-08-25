"""
Queue management system for YouTube Automation Bot
Handles job queuing, processing, and retry mechanisms
"""

import time
import json
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any
from enum import Enum
from dataclasses import dataclass, asdict
from queue import Queue, PriorityQueue
import uuid

from .logger import log_info, log_error, log_warning, log_debug
from .file_manager import file_manager

class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    CANCELLED = "cancelled"

class JobPriority(Enum):
    LOW = 3
    NORMAL = 2
    HIGH = 1
    URGENT = 0

@dataclass
class Job:
    id: str
    job_type: str
    priority: JobPriority
    data: Dict[Any, Any]
    status: JobStatus = JobStatus.PENDING
    created_at: datetime = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 3
    error_message: Optional[str] = None
    result: Optional[Dict[Any, Any]] = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
    
    def __lt__(self, other):
        # For priority queue comparison
        return self.priority.value < other.priority.value

class QueueManager:
    def __init__(self, max_workers: int = 2, retry_delay: int = 60):
        """Initialize queue manager"""
        self.max_workers = max_workers
        self.retry_delay = retry_delay
        self.job_queue = PriorityQueue()
        self.active_jobs: Dict[str, Job] = {}
        self.completed_jobs: Dict[str, Job] = {}
        self.job_handlers: Dict[str, Callable] = {}
        self.workers: List[threading.Thread] = []
        self.running = False
        self.lock = threading.Lock()
        
        # Statistics
        self.stats = {
            'total_jobs': 0,
            'completed_jobs': 0,
            'failed_jobs': 0,
            'retry_jobs': 0
        }
        
        log_info(f"Queue manager initialized with {max_workers} workers", "QUEUE_MANAGER")
    
    def register_handler(self, job_type: str, handler: Callable):
        """Register a handler function for specific job type"""
        self.job_handlers[job_type] = handler
        log_info(f"Handler registered for job type: {job_type}", "QUEUE_MANAGER")
    
    def add_job(self, job_type: str, data: Dict[Any, Any], 
                priority: JobPriority = JobPriority.NORMAL,
                max_retries: int = 3) -> str:
        """Add a new job to the queue"""
        job_id = str(uuid.uuid4())
        job = Job(
            id=job_id,
            job_type=job_type,
            priority=priority,
            data=data,
            max_retries=max_retries
        )
        
        self.job_queue.put(job)
        
        with self.lock:
            self.stats['total_jobs'] += 1
        
        log_info(f"Job added to queue: {job_id} (type: {job_type})", "QUEUE_MANAGER")
        return job_id
    
    def start_workers(self):
        """Start worker threads"""
        if self.running:
            log_warning("Workers already running", "QUEUE_MANAGER")
            return
        
        self.running = True
        
        for i in range(self.max_workers):
            worker = threading.Thread(target=self._worker_loop, args=(i,))
            worker.daemon = True
            worker.start()
            self.workers.append(worker)
        
        log_info(f"Started {self.max_workers} worker threads", "QUEUE_MANAGER")
    
    def stop_workers(self):
        """Stop all worker threads"""
        self.running = False
        
        # Wait for workers to finish
        for worker in self.workers:
            worker.join(timeout=10)
        
        self.workers.clear()
        log_info("All workers stopped", "QUEUE_MANAGER")
    
    def _worker_loop(self, worker_id: int):
        """Main worker loop"""
        log_info(f"Worker {worker_id} started", "QUEUE_MANAGER")
        
        while self.running:
            try:
                # Get job from queue (timeout to check if we should stop)
                job = self.job_queue.get(timeout=1)
                
                if job:
                    self._process_job(job, worker_id)
                    self.job_queue.task_done()
                    
            except:
                # Timeout or queue empty, continue loop
                continue
        
        log_info(f"Worker {worker_id} stopped", "QUEUE_MANAGER")
    
    def _process_job(self, job: Job, worker_id: int):
        """Process a single job"""
        log_info(f"Worker {worker_id} processing job {job.id} (type: {job.job_type})", "QUEUE_MANAGER")
        
        # Update job status
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now()
        
        with self.lock:
            self.active_jobs[job.id] = job
        
        try:
            # Get handler for job type
            handler = self.job_handlers.get(job.job_type)
            if not handler:
                raise ValueError(f"No handler registered for job type: {job.job_type}")
            
            # Execute job
            result = handler(job.data)
            
            # Job completed successfully
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now()
            job.result = result
            
            with self.lock:
                self.active_jobs.pop(job.id, None)
                self.completed_jobs[job.id] = job
                self.stats['completed_jobs'] += 1
            
            log_info(f"Job {job.id} completed successfully", "QUEUE_MANAGER")
            
        except Exception as e:
            # Job failed
            job.error_message = str(e)
            log_error(f"Job {job.id} failed: {str(e)}", "QUEUE_MANAGER")
            
            # Check if we should retry
            if job.retry_count < job.max_retries:
                self._schedule_retry(job)
            else:
                # Max retries reached
                job.status = JobStatus.FAILED
                job.completed_at = datetime.now()
                
                with self.lock:
                    self.active_jobs.pop(job.id, None)
                    self.completed_jobs[job.id] = job
                    self.stats['failed_jobs'] += 1
                
                log_error(f"Job {job.id} failed permanently after {job.retry_count} retries", "QUEUE_MANAGER")
    
    def _schedule_retry(self, job: Job):
        """Schedule job for retry"""
        job.retry_count += 1
        job.status = JobStatus.RETRYING
        
        with self.lock:
            self.active_jobs.pop(job.id, None)
            self.stats['retry_jobs'] += 1
        
        log_info(f"Scheduling retry {job.retry_count}/{job.max_retries} for job {job.id}", "QUEUE_MANAGER")
        
        # Schedule retry after delay
        def retry_job():
            time.sleep(self.retry_delay)
            job.status = JobStatus.PENDING
            self.job_queue.put(job)
        
        retry_thread = threading.Thread(target=retry_job)
        retry_thread.daemon = True
        retry_thread.start()
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific job"""
        # Check active jobs
        if job_id in self.active_jobs:
            job = self.active_jobs[job_id]
            return self._job_to_dict(job)
        
        # Check completed jobs
        if job_id in self.completed_jobs:
            job = self.completed_jobs[job_id]
            return self._job_to_dict(job)
        
        return None
    
    def get_queue_stats(self) -> Dict[str, Any]:
        """Get queue statistics"""
        with self.lock:
            return {
                'queue_size': self.job_queue.qsize(),
                'active_jobs': len(self.active_jobs),
                'completed_jobs': len(self.completed_jobs),
                'stats': self.stats.copy(),
                'workers_running': len(self.workers),
                'is_running': self.running
            }
    
    def get_active_jobs(self) -> List[Dict[str, Any]]:
        """Get list of currently active jobs"""
        with self.lock:
            return [self._job_to_dict(job) for job in self.active_jobs.values()]
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending job"""
        # Note: Cannot cancel running jobs, only pending ones
        with self.lock:
            if job_id in self.active_jobs:
                job = self.active_jobs[job_id]
                if job.status == JobStatus.PENDING:
                    job.status = JobStatus.CANCELLED
                    job.completed_at = datetime.now()
                    self.completed_jobs[job_id] = self.active_jobs.pop(job_id)
                    log_info(f"Job {job_id} cancelled", "QUEUE_MANAGER")
                    return True
        
        return False
    
    def clear_completed_jobs(self, older_than_hours: int = 24):
        """Clear completed jobs older than specified hours"""
        cutoff_time = datetime.now() - timedelta(hours=older_than_hours)
        
        with self.lock:
            jobs_to_remove = []
            for job_id, job in self.completed_jobs.items():
                if job.completed_at and job.completed_at < cutoff_time:
                    jobs_to_remove.append(job_id)
            
            for job_id in jobs_to_remove:
                self.completed_jobs.pop(job_id, None)
            
            log_info(f"Cleared {len(jobs_to_remove)} old completed jobs", "QUEUE_MANAGER")
    
    def _job_to_dict(self, job: Job) -> Dict[str, Any]:
        """Convert job to dictionary"""
        return {
            'id': job.id,
            'job_type': job.job_type,
            'status': job.status.value,
            'priority': job.priority.name,
            'created_at': job.created_at.isoformat() if job.created_at else None,
            'started_at': job.started_at.isoformat() if job.started_at else None,
            'completed_at': job.completed_at.isoformat() if job.completed_at else None,
            'retry_count': job.retry_count,
            'max_retries': job.max_retries,
            'error_message': job.error_message,
            'has_result': job.result is not None
        }
    
    def save_state(self, filename: str = "queue_state.json"):
        """Save queue state to file"""
        try:
            state = {
                'stats': self.stats,
                'active_jobs': [self._job_to_dict(job) for job in self.active_jobs.values()],
                'completed_jobs': [self._job_to_dict(job) for job in self.completed_jobs.values()]
            }
            
            file_manager.save_json(state, filename)
            log_info("Queue state saved", "QUEUE_MANAGER")
        except Exception as e:
            log_error("Failed to save queue state", "QUEUE_MANAGER", e)

# Global queue manager instance
queue_manager = QueueManager()

# Export commonly used functions
def add_job(job_type: str, data: Dict[Any, Any], 
           priority: JobPriority = JobPriority.NORMAL) -> str:
    return queue_manager.add_job(job_type, data, priority)

def start_workers():
    queue_manager.start_workers()

def stop_workers():
    queue_manager.stop_workers()

def get_queue_stats():
    return queue_manager.get_queue_stats()