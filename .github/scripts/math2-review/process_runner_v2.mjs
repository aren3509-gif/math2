import { CopilotClient } from '@github/copilot-sdk';
import fs from 'node:fs';

const dir='/tmp/math2-flow-v2';
const prompts=JSON.parse(fs.readFileSync(dir+'/prompts.json','utf8'));
const client=new CopilotClient();
try {
  await client.start();
  const session=await client.createSession({
    model:'auto',
    onPermissionRequest: (request) => {
      if (request.kind === 'read' || (request.kind === 'mcp' && request.readOnly === true)) {
        return {kind:'approve-once'};
      }
      return {kind:'reject',feedback:'本次是独立只读教学维护审查，禁止修改文件、运行Shell命令或未经授权访问外部资源。'};
    },
  });
  const sessionId=session.sessionId||'unavailable';
  fs.writeFileSync(dir+'/session.txt',sessionId);
  console.log('FLOW_V2_SESSION='+sessionId);
  for(const job of prompts){
    console.log('FLOW_V2_REQUEST='+JSON.stringify({phase:job.phase,chars:job.prompt.length}));
    const response=await session.sendAndWait({prompt:job.prompt},240000);
    const text=response?.data?.content||'';
    fs.writeFileSync(dir+'/'+job.phase+'.json.raw',text);
    console.log('FLOW_V2_REPLY='+JSON.stringify({phase:job.phase,chars:text.length}));
    if(!text){throw new Error('Independent audit reply empty for '+job.phase)}
  }
  await session.disconnect();
} catch(e){
  console.error('FLOW_V2_SDK_ERROR='+String(e).slice(0,800));
  process.exitCode=2;
} finally {
  await client.stop();
}
