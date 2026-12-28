using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using System.Runtime.Loader;
using System.Diagnostics;
using System.Text;
static class Engine {
 public static Func<int,string?,int> Compile(string src){
 var tree=CSharpSyntaxTree.ParseText(src,path:"Pricing.cs",encoding:Encoding.UTF8);
 var comp=CSharpCompilation.Create("Policy"+Guid.NewGuid().ToString("N"),[tree],[MetadataReference.CreateFromFile(typeof(object).Assembly.Location)],new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary,optimizationLevel:OptimizationLevel.Debug));
 using var stream=new MemoryStream();using var pdb=new MemoryStream();
 var result=comp.Emit(stream,pdb);
 if(!result.Success)throw new Exception(string.Join(" ",result.Diagnostics.Take(3)));
 stream.Position=0;pdb.Position=0;var module=new AssemblyLoadContext(null,true);
 var func=module.LoadFromStream(stream,pdb).GetType("Pricing")!.GetMethod("Due")!.CreateDelegate<Func<int,string?,int>>();
 module.Unload();return func;
 }
 public static string Trace(Exception ex)=>ex.GetType().FullName+": "+ex.Message+"\n"+string.Join("\n",new StackTrace(ex,true).GetFrames().Take(3).Select(f=>"   at "+f.GetMethod()!.DeclaringType!.Name+"."+f.GetMethod()!.Name+" in "+Path.GetFileName(f.GetFileName())+":line "+f.GetFileLineNumber()));
}
