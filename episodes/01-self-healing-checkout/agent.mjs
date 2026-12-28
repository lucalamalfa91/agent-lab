import {getLlama,LlamaChatSession} from "node-llama-cpp";
import {createInterface} from 'node:readline';
const llama=await getLlama({gpu:false,build:'never'});
const model=await llama.loadModel({modelPath:process.env.MODEL||'model.gguf'});
const ctx=await model.createContext({contextSize:2048,threads:5});
const grammar=await llama.createGrammar({grammar:String.raw`root ::= "LINE " [1-9] [0-9]? "\n" "PATCH return " [^\n;\x60]+ ";" "\n" test "\n" test
test ::= "Check(" [0-9]+ ", " ("null" | "\"" [a-zA-Z0-9 ]* "\"") ", " [0-9]+ ");"`});
const send=x=>console.log('RESULT '+JSON.stringify(x));
send({ready:true});
for await (const line of createInterface({input:process.stdin})){
 const data=JSON.parse(line),seq=ctx.getSequence()
 try{
 const session=new LlamaChatSession({contextSequence:seq,systemPrompt:"You write minimal C# bug fixes. Preserve the method signature and return type. Never call a function recursively. Output exactly the four requested lines."});
 const prompt=data.feedback && data.trace.includes("NullReferenceException") ? `Source (numbers for reference)
${data.source.trimEnd().split('\n').map((x,i)=>(i+1)+' '+x).join('\n')}
Crash:
${data.trace}
Request: ${JSON.stringify(data.request)}
Diagnose the exception. Select the failing line and rewrite it safely in C#. Edit a return statement in the failing method. Do not reference variables outside their scope. Never copy a different line. Handle null values before calling instance methods. Use idiomatic null-safe syntax and no backticks.
Write two C# unit tests with Check(priceCents, promo, expectedCents). Missing promo pays FULL price. SAVE10 subtracts 1000 cents. Ignore surrounding spaces. No discounts under 1000 cents.
LINE <the first stack frame line number>
PATCH <the original statement on that line with the minimum edit required for null safety>
Check for the crashing request, unchanged total.
Check for "SAVE10", reduced total.
${data.feedback||''}` : `Source (numbers for reference)
${data.source.trimEnd().split('\n').map((x,i)=>(i+1)+' '+x).join('\n')}
Crash:
${data.trace}
Request: ${JSON.stringify(data.request)}
Diagnose the exception. Select the failing line and rewrite it safely in C#. Edit a return statement in the failing method. Do not reference variables outside their scope. Never copy a different line. No backticks.
Write two C# unit tests with Check(priceCents, promo, expectedCents). Missing promo pays FULL price. SAVE10 subtracts 1000 cents. Ignore surrounding spaces. No discounts under 1000 cents.
LINE <number of the faulty source line>
PATCH <the original statement on that line with a minimal correction>
Check for the crashing request, unchanged total.
Check for "SAVE10", reduced total.
${data.feedback||''}`;
 const result=await session.prompt(prompt,{grammar,onTextChunk:chunk=>send({chunk}),temperature:0,maxTokens:155,seed:42});
 const [n,fix,regression,discount]=result.split('\n');
 send({result:{line:Number(n.slice(5)),replacement:fix.slice(6),regression,discount}});
 }catch(e){send({error:String(e)})}finally{seq.dispose()}
}
