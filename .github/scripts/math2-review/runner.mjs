import { CopilotClient } from '@github/copilot-sdk';
import fs from 'node:fs';
const prompt=fs.readFileSync('/tmp/math2-review-sdk/prompt.txt','utf8');
const client=new CopilotClient();
try {
  await client.start();
  const session=await client.createSession({model:'auto'});
  const paths=fs.existsSync('/tmp/math2-review-sdk/attachments.json')?JSON.parse(fs.readFileSync('/tmp/math2-review-sdk/attachments.json','utf8')):[];
  const attachments=paths.map(path=>({type:'file',path,displayName:path.split('/').pop()}));
  const reply=await session.sendAndWait({prompt,attachments},220000);
  const data=reply?.data?.content||'';
  fs.writeFileSync('/tmp/math2-review-sdk/raw.txt',data);
  fs.writeFileSync('/tmp/math2-review-sdk/session.txt',session.sessionId||'unavailable');
  console.log('MATH2_SDK_REPLY='+JSON.stringify({session:session.sessionId||'',characters:data.length}));
  await session.disconnect();
} catch(error) {
  console.error('MATH2_SDK_ERROR='+String(error).slice(0,900));
  process.exitCode=3;
} finally {
  await client.stop();
}
