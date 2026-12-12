/* BRACE v33 — strict HTTPS original-readback gate over retained v32.
 * Unlike earlier modeled transports, production mode uses native HTTPS fetch
 * with redirect rejection, exact final URL, size cap and identity checks.
 * Injected fetch implementations are for adversarial tests only.
 * An actual external operator remains UNVERIFIED until separately enrolled.
 */
import {BraceHold,canonical,sha256} from "./brace-ledger.mjs";
import {OffhostHighwaterV32} from "./brace-offhost-highwater-v32.mjs";
import {strictWitnessUrl} from "./brace-cross-origin-v23.mjs";
const H=/^[a-f0-9]{64}$/,ROLES=["anchor-a","anchor-b"];
const hold=m=>{throw new BraceHold("{{ why? [[ d i d (( u stop )) ]] }}: "+m);};
const check=(x,m)=>{if(!x)hold(m);};
const exact=(x,keys)=>check(x&&typeof x==="object"&&!Array.isArray(x)&&
 Object.keys(x).sort().join("|")===keys.slice().sort().join("|"),"exact readback fields required");
export async function strictLiveOriginal(url,host,{fetchImpl=fetch,maxBytes=65536}={}){
 strictWitnessUrl(url,host);
 check(Number.isSafeInteger(maxBytes)&&maxBytes>0&&maxBytes<=65536,"invalid original ceiling");
 let response;
 try{response=await fetchImpl(url,{redirect:"error",cache:"no-store",credentials:"omit",mode:"cors"});}
 catch{hold("network failure, redirect, or TLS readback denied");}
 check(response?.ok===true&&response.status===200&&response.url===url&&
  response.redirected===false&&response.type!=="opaqueredirect"&&response.type!=="opaque",
  "untrusted HTTP status or changed final URL");
 const header=response.headers?.get?.("content-length");
 if(header!==undefined&&header!==null){
  check(/^(0|[1-9][0-9]*)$/.test(header)&&BigInt(header)<=BigInt(maxBytes),
   "declared original length invalid");
 }
 let bytes;
 try{
  const reader=response.body?.getReader?.();
  if(reader){
   const parts=[];let total=0;
   try{
    while(true){
     const {done,value}=await reader.read();
     if(done)break;
     check(value instanceof Uint8Array,"invalid HTTP chunk");
     total+=value.byteLength;
     check(total<=maxBytes,"streamed original exceeds limit");
     parts.push(value);
    }
   }finally{reader.releaseLock?.();}
   bytes=new Uint8Array(total);let n=0;
   for(const p of parts){bytes.set(p,n);n+=p.length;}
  }else{
   bytes=new Uint8Array(await response.arrayBuffer());
   check(bytes.length<=maxBytes,"original too long");
  }
 }catch(e){hold("unreadable or oversize HTTPS original: "+e.message);}
 check(bytes.length>0,"empty original denied");
 return bytes;
}
export class LiveOriginalGateV33{
 constructor({v32Config,v32Tip,fetchImpls=null,expectedOriginals}){
  check(v32Config&&H.test(v32Tip)&&typeof v32Config.databasePath==="string",
   "pinned v32 source required");
  exact(expectedOriginals,ROLES);
  for(const role of ROLES){
   exact(expectedOriginals[role],["url","sha"]);
   strictWitnessUrl(expectedOriginals[role].url,v32Config.hosts[role]);
   check(H.test(expectedOriginals[role].sha),"missing externally pinned original SHA");
  }
  if(fetchImpls!==null){
   exact(fetchImpls,ROLES);
   check(fetchImpls[ROLES[0]]!==fetchImpls[ROLES[1]],"shared network reader");
   for(const role of ROLES)check(typeof fetchImpls[role]==="function","reader missing");
  }
  this.v32Config=v32Config;this.tip=v32Tip;
  this.expectedOriginals=expectedOriginals;this.fetchImpls=fetchImpls;this.hold=false;
 }
 async qualify(){
  check(!this.hold,"session HOLD");
  try{
   const transports={};
   for(const role of ROLES){
    transports[role]=async(url,host)=>strictLiveOriginal(url,host,
     {fetchImpl:this.fetchImpls?.[role]??fetch});
   }
   const v32=new OffhostHighwaterV32({...this.v32Config,transports,trustedTip:this.tip});
   const result=await v32.reopen();
   check(result.ledger.records.length>0,"no historical signed witness originals");
   const last=result.ledger.records.at(-1);
   let note;try{note=JSON.parse(last.note);}catch{hold("invalid retained original note");}
   for(const [role,prefix] of [["anchor-a","a"],["anchor-b","b"]]){
    const pinned=this.expectedOriginals[role];
    check(note[prefix+"Url"]===pinned.url&&note[prefix+"Sha"]===pinned.sha,
     "last retained checkpoint disagrees with independent caller pin");
    const a=await transports[role](pinned.url,this.v32Config.hosts[role]);
    const b=await transports[role](pinned.url,this.v32Config.hosts[role]);
    check(Buffer.from(a).equals(Buffer.from(b))&&
     await sha256(new TextDecoder("utf-8",{fatal:true}).decode(a))===pinned.sha,
     "live final source bytes differ");
   }
   return {historicalPairs:result.ledger.records.length,
    liveOriginalReadbackVerified:true,syntheticTestMode:this.fetchImpls!==null,
    independentAdministratorsProven:false,offHostPowerLossProven:false,
    externalFinality:"HOLD"};
  }catch(e){this.hold=true;hold(e.message);}
 }
}
