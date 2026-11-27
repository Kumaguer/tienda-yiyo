using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;

internal static class Launcher {
    [STAThread]
    private static void Main() {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, "runtime", "pythonw.exe");
        string app = Path.Combine(root, "codigo", "app.py");
        try {
            if (!File.Exists(python) || !File.Exists(app)) {
                MessageBox.Show("Copia y extrae la carpeta completa de Tienda Yiyo. No muevas el ejecutable solo.", "Tienda Yiyo");
                return;
            }
            var info = new ProcessStartInfo(python, "\"" + app + "\"");
            info.UseShellExecute = false;
            info.WorkingDirectory = root;
            info.CreateNoWindow = true;
            info.EnvironmentVariables["YIYO_HOME"] = root;
            info.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
            info.EnvironmentVariables.Remove("PYTHONHOME");
            info.EnvironmentVariables.Remove("PYTHONPATH");
            Process.Start(info);
        } catch (Exception ex) {
            MessageBox.Show("No se pudo abrir Tienda Yiyo.\n" + ex.Message, "Tienda Yiyo");
        }
    }
}
