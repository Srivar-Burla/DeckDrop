// DeckDrop launcher. Built by setup.bat into "DeckDrop.exe" with the
// C# compiler that ships in Windows. It starts app.py with the private Python
// in .venv (pythonw: no console window) and exits. If .venv is missing it
// offers to run setup first.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

static class Launcher
{
    const string Title = "DeckDrop";

    [STAThread]
    static void Main(string[] args)
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string pyw = Path.Combine(dir, @".venv\Scripts\pythonw.exe");
        string app = Path.Combine(dir, "app.py");

        if (!File.Exists(app))
        {
            MessageBox.Show("app.py is missing from " + dir + ". Keep this exe in the DeckDrop folder.",
                Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }

        if (!File.Exists(pyw))
        {
            var answer = MessageBox.Show(
                "DeckDrop needs a one-time setup (a minute or two, needs internet). Run it now?",
                Title, MessageBoxButtons.OKCancel, MessageBoxIcon.Information);
            if (answer != DialogResult.OK) return;
            var setup = Process.Start(new ProcessStartInfo("cmd.exe",
                "/c \"\"" + Path.Combine(dir, "setup.bat") + "\" /fromapp\"")
            { WorkingDirectory = dir, UseShellExecute = false });
            setup.WaitForExit();
            if (!File.Exists(pyw))
            {
                MessageBox.Show("Setup did not finish. Double-click setup.bat to see what went wrong.",
                    Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
        }

        string extra = args.Length > 0 ? " " + string.Join(" ", args) : "";
        Process.Start(new ProcessStartInfo(pyw, "\"" + app + "\"" + extra)
        { WorkingDirectory = dir, UseShellExecute = false });
    }
}
