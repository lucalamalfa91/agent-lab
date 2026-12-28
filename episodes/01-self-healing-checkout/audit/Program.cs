using System.Text.Json;
var broken=Engine.Compile(File.ReadAllText("src/Pricing.cs"));
var repaired=Engine.Compile(File.ReadAllText("artifacts/Pricing.cs"));
var rules=File.ReadAllLines("artifacts/Regression.csx").Where(x=>x.Trim()!="").Select(Validate.Test).ToList();
if(rules.Count!=2)throw new Exception("Two tests required");
try{rules[0](broken);throw new Exception("Test failed to catch original bug");}
catch(NullReferenceException){Console.WriteLine("RED: reproduced original NullReferenceException");}
if(!rules[1](broken)||!rules.All(t=>t(repaired)))throw new Exception("Generated regression failed");
Console.WriteLine("GREEN: both generated tests passed on patched code");
int count=0;
foreach(var cents in new[]{0,1,998,999,1000,1001,5000,8000,9876,100000})
foreach(var code in new string?[]{null,"","  ","SAVE10","  SAVE10 ", "save10","OTHER","XSAVE10","SAVE10!","\tSAVE10\r\n"}){
 int expected=cents>=1000&&code?.Trim()=="SAVE10"?cents-1000:cents;
 if(repaired(cents,code)!=expected)throw new Exception("Additional check failed");
 count++;
}
Console.WriteLine("Post-run audit passed: "+count+" input pairs");
