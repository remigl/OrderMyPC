using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.IO.Compression;
using System.Reflection;
static class SmartSorter {
    [STAThread] static int Main(string[] args) {
        try {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            bool test=Array.IndexOf(args,"--smoke")>=0;
#if SETUP
            string dest=test ? Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString()) :
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","SmartSorter","0.2.4");
            if(Directory.Exists(dest)) throw new IOException("Ce dossier existe déjà. Déplacez-le avant de réinstaller : "+dest);
            if(!test && MessageBox.Show("Installer SmartSorter dans "+dest+" et créer un raccourci dans le menu Démarrer ?","SmartSorter",MessageBoxButtons.YesNo)!=DialogResult.Yes) return 0;
            Directory.CreateDirectory(dest);
            string zip=Path.Combine(dest,"payload.zip");
            using(var src=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload"))
            using(var output=File.Open(zip,FileMode.CreateNew)) src.CopyTo(output);
            ZipFile.ExtractToDirectory(zip,dest);
            File.Delete(zip);
            string exe=Path.Combine(dest,"SmartSorter.exe");
            if(test) {
                int result=Run(exe,"--smoke",dest,true);
                Directory.Delete(dest,true);
                return result;
            }
            dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            string link=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"SmartSorter 0.2.4.lnk");
            if(!File.Exists(link)){
                dynamic sc=shell.CreateShortcut(link);
                sc.TargetPath=exe;
                sc.Arguments="--installed";
                sc.WorkingDirectory=dest;
                sc.Save();
            }
            return Run(exe,"--installed",dest,false);
#else
            return Run(Path.Combine(root,"runtime","pythonw.exe"),"\""+Path.Combine(root,"app.py")+"\" "+(test?"--smoke":Array.IndexOf(args,"--installed")>=0?"--installed":"--portable"),root,true);
#endif
        } catch(Exception e) {
            if(Array.IndexOf(args,"--smoke")<0) MessageBox.Show(e.Message,"SmartSorter");
            return 1;
        }
    }
    static int Run(string exe,string args,string cwd,bool wait){
        var p=Process.Start(new ProcessStartInfo(exe,args){UseShellExecute=false,WorkingDirectory=cwd});
        if(!wait) return 0;
        p.WaitForExit();
        return p.ExitCode;
    }
}
