using System.Diagnostics;
using System.Text.Json;
using System.Text.RegularExpressions;
var builder=WebApplication.CreateBuilder(args);
var app=builder.Build();
var api="http://127.0.0.1:5182";
var source=File.ReadAllText("src/Pricing.cs").Replace("\r","");
var fault=Engine.Compile(source);
Func<int,string?,int> baseline=(price,coupon)=>price>=1000&&string.Equals(coupon?.Trim(),"SAVE10",StringComparison.Ordinal)?price-1000:price;
var live=baseline;
var gate=new SemaphoreSlim(1);
var proc=Process.Start(new ProcessStartInfo("node","agent.mjs"){RedirectStandardInput=true,RedirectStandardOutput=true,UseShellExecute=false})!;
async Task<JsonElement> Read(){
 while(await proc.StandardOutput.ReadLineAsync() is string line)
 if(line.StartsWith("RESULT "))return JsonSerializer.Deserialize<JsonElement>(line[7..]);
 throw new Exception("Worker offline");
}
if(!(await Read()).GetProperty("ready").GetBoolean())throw new Exception();
app.Lifetime.ApplicationStopping.Register(()=>{if(!proc.HasExited)proc.Kill(true);});
app.Use(async(ctx,next)=>{
 if(ctx.Request.Host.Value!="127.0.0.1:5182" || (ctx.Request.Method=="POST" && ctx.Request.Headers["X-Lab"]!="1")){ctx.Response.StatusCode=403;return;}
 await next();
});
app.MapGet("/",()=>Results.File(Path.GetFullPath("live.html"),"text/html"));
app.MapGet("/checkout",(string? promo)=>{
 try{return Results.Json(new {due=Volatile.Read(ref live)(8000,promo)});}
 catch(Exception ex){return Results.Json(new {trace=Engine.Trace(ex)},statusCode:500);}
});
app.MapPost("/reset",()=>{if(!gate.Wait(0))return Results.Conflict();try{Interlocked.Exchange(ref live,baseline);return Results.Ok();}finally{gate.Release();}});
app.MapPost("/experiment",async (HttpContext http)=>{
 if(!gate.Wait(0)){http.Response.StatusCode=409;return;}
 var sw=Stopwatch.StartNew();
 http.Response.ContentType="application/x-ndjson";
 async Task Emit(string step,object data){
 var row=JsonSerializer.Serialize(new{step,ms=sw.ElapsedMilliseconds,data});
 Console.WriteLine("TRACE "+row);
 await http.Response.WriteAsync(row+"\n");await http.Response.Body.FlushAsync();
 }
 using var client=new HttpClient(new HttpClientHandler{UseProxy=false}){BaseAddress=new Uri(api)};
 async Task<(int status,string body)> Check(string path="/checkout"){
 var res=await client.GetAsync(path);return ((int)res.StatusCode,await res.Content.ReadAsStringAsync());
 }
 try{
 var start=await Check();if(start.status!=200)throw new Exception("Reset first");
 await Emit("before",new{start.status,start.body});
 Interlocked.Exchange(ref live,fault);
 var fail=await Check();
 if(fail.status!=500)throw new Exception("Fault not reproduced");
 var trace=JsonSerializer.Deserialize<JsonElement>(fail.body).GetProperty("trace").GetString();
 var request=new{cents=8000,promo=(string?)null};
 await Emit("fault",new{fail.status,trace,request});
 string feedback="";
 for(int round=1;round<=3;round++){
 var input=new{source,trace,request,feedback};
 await Emit("model",new{round,input});
 await proc.StandardInput.WriteLineAsync(JsonSerializer.Serialize(input));await proc.StandardInput.FlushAsync();
 JsonElement reply;
 do{reply=await Read().WaitAsync(TimeSpan.FromSeconds(320));if(reply.TryGetProperty("chunk",out var token))await Emit("chunk",new{text=token.GetString()});}while(reply.TryGetProperty("chunk",out _));
 if(!reply.TryGetProperty("result",out var output))throw new Exception("Inference error");
 await Emit("proposal",output);
 try{
 var line=output.GetProperty("line").GetInt32();
 var fixedLine=output.GetProperty("replacement").GetString()!.Trim();
 var a=output.GetProperty("regression").GetString()!.Trim();
 var b=output.GetProperty("discount").GetString()!.Trim();
 var patched=Validate.Patch(source,line,fixedLine);
 var tests=new[]{Validate.Test(a),Validate.Test(b)};
 if(!Regex.IsMatch(a,@"^Check\(8000,\s*null,")||!b.Contains("SAVE10"))throw new Exception("Reproduce 8000, null in first test. Cover SAVE10 in second.");
 bool reproduced=false;
 try{tests[0](fault);}catch(NullReferenceException){reproduced=true;}
 if(!reproduced||!tests[1](fault))throw new Exception("First test must reproduce exception and second must pass originally.");
 await Emit("red",new{test=a,exception="NullReferenceException",discountPassed=true});
 if(!tests.All(test=>test(baseline)))throw new Exception("Incorrect expected price in generated assertions. Missing coupon pays full price, valid coupon subtracts 1000.");
 var fn=Engine.Compile(patched);
 await Emit("diff",new{line,old=source.Split('\n')[line-1].Trim(),replacement=fixedLine});
 if(!tests.All(test=>test(fn)))throw new Exception("One generated assertion failed on candidate");
 await Emit("green",new{tests=new[]{a,b},passed=2});
 var probes=new List<object>();
 foreach(int cents in new[]{999,8000,10001,15500})
 foreach(string? promo in new string?[]{null,"","  ","SAVE10","  SAVE10 ","save10","OTHER","XSAVE10","SAVE10!"}){
 int expected=baseline(cents,promo),actual=fn(cents,promo);
 if(actual!=expected)throw new Exception($"Independent test failed: {cents}, [{promo}], expected {expected}, got {actual}");
 probes.Add(new{cents,promo,expected,actual});
 }
 await Emit("gate",new{passed=probes.Count,probes});
 Directory.CreateDirectory("artifacts");
 File.WriteAllText("artifacts/Pricing.cs",patched);
 File.WriteAllText("artifacts/Regression.csx",a+"\n"+b+"\n");
 Interlocked.Exchange(ref live,fn);
 await Emit("promoted",new{scope="sandbox"});
 var after=await Check();var discount=await Check("/checkout?promo=SAVE10");
 if(after.status!=200||discount.status!=200||after.body!=start.body||JsonSerializer.Deserialize<JsonElement>(discount.body).GetProperty("due").GetInt32()!=7000){Interlocked.Exchange(ref live,baseline);throw new Exception("Canary failed");}
 await Emit("recovered",new{after.status,after.body,discount=discount.body});return;
 }catch(Exception e){Interlocked.Exchange(ref live,fault);feedback="Last attempt: "+output.GetRawText()+" Rejected: "+e.Message;await Emit("rejected",new{round,feedback});}
 }
 Interlocked.Exchange(ref live,baseline);await Emit("blocked",new{rollback=true});
 }catch(Exception ex){Interlocked.Exchange(ref live,baseline);await Emit("aborted",new{error=ex.Message,rollback=true});}
 finally{gate.Release();}
});
app.Run(api);
