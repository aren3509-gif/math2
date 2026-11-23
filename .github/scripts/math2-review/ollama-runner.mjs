import fs from "node:fs";
import http from "node:http";
import {randomUUID} from "node:crypto";
const side=process.env.MATH2_REVIEW_SIDE||"A";
const prompt=fs.readFileSync("/tmp/math2-review-sdk/prompt.txt","utf8");
const list=fs.existsSync("/tmp/math2-review-sdk/attachments.json")?
 JSON.parse(fs.readFileSync("/tmp/math2-review-sdk/attachments.json","utf8")):[];
const images=list.filter(p=>fs.existsSync(p)).slice(0,6).map(p=>fs.readFileSync(p).toString("base64"));
const seed=side==="B"?193:17;
const payload={model:"qwen3-vl:2b-instruct",
 messages:[{role:"user",content:prompt,images}],
 stream:true,think:false,format:"json",
 options:{temperature:0.12,seed,num_ctx:16384,num_predict:2400}};
const encoded=JSON.stringify(payload);
function callLocalOllama(){
 return new Promise((resolve,reject)=>{
   const req=http.request("http://127.0.0.1:11434/api/chat",{
     method:"POST",
     headers:{"Content-Type":"application/json","Content-Length":Buffer.byteLength(encoded)}
   },res=>{
     let pending="",raw="",final={},errorText="";
     res.setTimeout(0);
     res.on("data",bytes=>{
       const part=bytes.toString("utf8");
       if(res.statusCode!==200){errorText+=part;return;}
       pending+=part;
       for(;;){
         const cut=pending.indexOf("\n");
         if(cut<0)break;
         const line=pending.slice(0,cut).trim();pending=pending.slice(cut+1);
         if(!line)continue;
         let frame;try{frame=JSON.parse(line)}catch(e){reject(Error("invalid NDJSON:"+line.slice(0,300)));return;}
         if(frame.error){reject(Error("Ollama: "+frame.error));return;}
         raw+=frame?.message?.content||"";
         if(frame.done)final=frame;
       }
     });
     res.on("end",()=>{
       if(res.statusCode!==200)return reject(Error("Ollama HTTP "+res.statusCode+" "+errorText.slice(0,600)));
       resolve({raw,final});
     });
     res.on("error",reject);
   });
   req.on("error",reject);
   req.setTimeout(0);
   req.end(encoded);
 });
}
try{
 const {raw,final}=await callLocalOllama();
 if(!raw.trim())throw Error("empty independently generated model verdict");
 fs.writeFileSync("/tmp/math2-review-sdk/raw.txt",raw);
 const session="LOCAL-QWEN3VL2B-"+side+"-"+randomUUID();
 fs.writeFileSync("/tmp/math2-review-sdk/session.txt",session);
 console.log("MATH2_LOCAL_AUDIT_RESPONSE="+JSON.stringify({
    side,session,images:images.length,
    inputTokens:final.prompt_eval_count,outputTokens:final.eval_count,
    evalSeconds:Math.round((final.eval_duration||0)/1e9),
    characters:raw.length
 }));
}catch(e){
 console.error("MATH2_LOCAL_AUDIT_ERROR="+String(e).slice(0,950));
 process.exitCode=3;
}
