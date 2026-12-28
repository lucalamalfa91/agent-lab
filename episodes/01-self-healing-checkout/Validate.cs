using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using System.Runtime.Loader;
using System.Text.RegularExpressions;
static class Validate {
 public static string Patch(string source,int line,string replacement){
 var lines=source.Split('\n');
 if(line<1||line>lines.Length||replacement.Length>200||replacement.IndexOfAny(['\n','\r','#','{','}'])>=0)throw new Exception("Use one plain C# line.");
 var original=lines[line-1].Trim();
 if(!original.EndsWith(';'))throw new Exception("Select a statement.");
 var ast=SyntaxFactory.ParseStatement(replacement);
 if(ast.ContainsDiagnostics||ast.DescendantTrivia().Any(t=>!t.IsKind(SyntaxKind.WhitespaceTrivia)))throw new Exception("Invalid C# statement.");
 foreach(var n in ast.DescendantNodesAndSelf()){
 if(n is not (ReturnStatementSyntax or ConditionalExpressionSyntax or LocalDeclarationStatementSyntax or VariableDeclarationSyntax or VariableDeclaratorSyntax or EqualsValueClauseSyntax or LiteralExpressionSyntax or IdentifierNameSyntax or BinaryExpressionSyntax or InvocationExpressionSyntax or MemberAccessExpressionSyntax or ConditionalAccessExpressionSyntax or MemberBindingExpressionSyntax or ParenthesizedExpressionSyntax or ArgumentListSyntax or ArgumentSyntax or PredefinedTypeSyntax or PrefixUnaryExpressionSyntax or IfStatementSyntax or IsPatternExpressionSyntax or ConstantPatternSyntax))throw new Exception("Unsupported syntax "+n.Kind());
 if(n is IdentifierNameSyntax id && !new[]{"var","promo","cents","tag","Trim","IsNullOrEmpty","IsNullOrWhiteSpace","string","String","Empty","Normalize","WithCoupon"}.Contains(id.Identifier.Text))throw new Exception("Forbidden identifier "+id);
 if(n is InvocationExpressionSyntax call && !new[]{"Trim","IsNullOrEmpty","IsNullOrWhiteSpace","Normalize","WithCoupon"}.Contains(call.Expression.GetLastToken().Text))throw new Exception("Call outside pricing policy");
 if(n is InvocationExpressionSyntax rec && rec.Expression.ToString() is "Normalize" or "WithCoupon")throw new Exception("Recursion rejected");
 }
 lines[line-1]=lines[line-1][..(lines[line-1].Length-lines[line-1].TrimStart().Length)]+replacement;
 return string.Join("\n",lines);
 }
 public static Func<Func<int,string?,int>,bool> Test(string code){
 if(code.Length>150||!Regex.IsMatch(code,"^Check\\(\\s*[0-9]{1,6}\\s*,\\s*(null|\\\"[A-Za-z0-9 ]{0,32}\\\")\\s*,\\s*[0-9]{1,6}\\s*\\);$"))throw new Exception("Use Check(int, string or null, int); literals.");
 var source="using System;public static class Regression { public static bool Run(Func<int,string,int> Due){bool pass=false;void Check(int price,string promo,int expected){pass=Due(price,promo)==expected;}"+code+"return pass;}}";
 var comp=CSharpCompilation.Create("Spec"+Guid.NewGuid().ToString("N"),[CSharpSyntaxTree.ParseText(source)],[MetadataReference.CreateFromFile(typeof(object).Assembly.Location)],new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));
 using var stream=new MemoryStream();var res=comp.Emit(stream);if(!res.Success)throw new Exception("Test compilation failed.");
 stream.Position=0;var module=new AssemblyLoadContext(null,true);
 var func=module.LoadFromStream(stream).GetType("Regression")!.GetMethod("Run")!.CreateDelegate<Func<Func<int,string?,int>,bool>>();
 module.Unload();return func;
 }
}
