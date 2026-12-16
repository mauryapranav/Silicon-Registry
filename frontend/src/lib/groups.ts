export type Group = {id:number; title:string; description:string; status:'SUGGESTED'|'OPEN'|'RESOLVED'|'DECLINED';
  component:{id:number;name:string};distribution:string; members:number|null; joined:boolean; review_reason?:string};
export type Message = {id:number;content:string;created_at:string;author:{id:number;username:string}|null};
