import type {Job,Task,Worker,Result} from "./types";
const base = "/api";
async function request<T>(path:string, options?:RequestInit):Promise<T>{
  const response=await fetch(`${base}${path}`,options);
  if(!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  return response.json() as Promise<T>;
}
export const api={
  submit:(input_file:string,partitions:number)=>request<{job_id:string}>("/jobs",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({input_file,partitions})}),
  jobs:()=>request<Job[]>("/jobs"),
  job:(id:string)=>request<Job>(`/jobs/${id}`),
  tasks:(id:string)=>request<Task[]>(`/jobs/${id}/tasks`),
  workers:()=>request<Worker[]>("/workers"),
  result:(id:string)=>request<Result>(`/jobs/${id}/result`)
};
