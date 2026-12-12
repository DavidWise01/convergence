/* BRACE v15 Node adapter for transactional SQLite CAS CLI.
 * Each read/CAS opens a fresh Python process, never in-memory state.
 * Caller MUST independently retain/pin expected snapshot tip.
 */
import {spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import {join,dirname} from "node:path";
import {BraceHold} from "./brace-ledger.mjs";
const SCRIPT=join(dirname(fileURLToPath(import.meta.url)),"sqlite_cas_v15.py");
const hold=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
export function sqliteCommand(path,request,{python="python3"}={}){
 if(typeof path!=="string"||!path.endsWith(".sqlite"))hold("invalid SQLite database path");
 const child=spawnSync(python,[SCRIPT,path],{
  input:JSON.stringify(request),encoding:"utf8",timeout:10000,maxBuffer:5*1024*1024,
  windowsHide:true});
 if(child.error||child.status!==0)hold("SQLite operation did not acknowledge: "+
  (child.error?.message||"exit "+child.status+" "+(child.stderr||"").slice(0,240)));
 let answer;try{answer=JSON.parse(child.stdout);}catch{hold("invalid SQLite response");}
 return answer;
}
export function sqliteCASStore(path,options={}){
 return {
  async read(){const result=sqliteCommand(path,{op:"read"},options);
   if(!Number.isSafeInteger(result.version)||!result.snapshot)hold("invalid SQLite snapshot");
   return result;},
  async compareAndSwap(expected,next){
   const result=sqliteCommand(path,{op:"cas",version:expected,snapshot:next},options);
   if(typeof result.won!=="boolean")hold("invalid CAS acknowledgment");
   return result.won;
  }
 };
}
