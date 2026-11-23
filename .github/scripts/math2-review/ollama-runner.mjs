import fs from "node:fs";
import { randomUUID } from "node:crypto";
const side=process.env.MATH2_REVIEW_SIDE||"A";
const prompt=fs.readFileSync("/tmp/math2-review-sdk/prompt.txt","utf8");
const list=fs.existsSync("/tmp/math2-review-sdk/attachments.json")?
 JSON.parse(fs.readFileSync("/tmp/math2-review-sdk/attachments.json","utf8")):[];
const images=list.filter(p=>fs.existsSync(p)).slice(0,6).map(p=>fs.readFileSync(p).toString("base64"));
const seed=side==="B"?193:17;
const url="http://127.0.0.1:11434/api/chat";
const req={model:"qwen3-vl:4b-instruct",
 messages:[{role:"user",content:prompt,images}],
 stream:true,think:false,format:"json",
 options:{temperature:0.12,seed,num_ctx:16384,num_predict:2400}};
try{
  const response=await fetch(url,{
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify(req),
    signal:AbortSignal.timeout(1000*840)
  });
  if(!response.ok)throw Error("ollama HTTP "+response.status+" "+(await response.text()).slice(0,400));
  let raw=""; let data={}; let pending="";
  for await (const chunk of response.body) {
    pending+=Buffer.from(chunk).toString("utf8");
    for (;;) {
      const cut=pending.indexOf("\n");
      if(cut<0)break;
      const part=pending.slice(0,cut).trim();pending=pending.slice(cut+1);
      if(!part)continue;
      let frame;try{frame=JSON.parse(part)}catch(err){throw Error("ollama bad NDJSON "+part.slice(0,130))}
      if(frame.error)throw Error(String(frame.error).slice(0,400));
      raw+=frame?.message?.content||"";
      if(frame.done)data=frame;
    }
  }
  if(!raw.trim())throw Error("empty local model JSON output");
  fs.writeFileSync("/tmp/math2-review-sdk/raw.txt",raw);
  const session="LOCAL-QWEN3VL4B-"+side+"-"+randomUUID();
  fs.writeFileSync("/tmp/math2-review-sdk/session.txt",session);
  console.log("MATH2_LOCAL_AUDIT_RESPONSE="+JSON.stringify({
    side,session,images:images.length,
    inputTokens:data.prompt_eval_count,outputTokens:data.eval_count,
    evalSeconds:Math.round((data.eval_duration||0)/1e9),
    characters:raw.length,
  }));
}catch(error){
  console.error("MATH2_LOCAL_AUDIT_ERROR="+String(error).slice(0,950));
  process.exitCode=3;
}