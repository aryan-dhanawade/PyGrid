export type Job = {id:string;status:string;created_at:string;partition_count:number;completed_tasks?:number;total_tasks?:number;completed_at?:string|null;error_message?:string|null};
export type Task = {id:string;partition_id:number;status:string;assigned_worker_id:string|null;attempt_count:number;last_error:string|null};
export type Worker = {worker_id:string;status:string;current_task_id:string|null};
export type Result = {result:Record<string,number>;total_words:number;unique_words:number};
