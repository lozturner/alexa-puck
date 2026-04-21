"""
Alexa Puck – borderless floating puck with system tray icon.
Uses pywebview (main thread) + Windows Forms NotifyIcon via pythonnet (no pystray needed).
"""
import webview
import threading
import os
import sys
import base64
import subprocess
import ctypes

HERE = os.path.dirname(os.path.abspath(
    sys.executable if getattr(sys, 'frozen', False) else __file__
))
HTML_PATH = os.path.join(HERE, 'puck.html')

window = None
visible = True


class Api:
    def resize(self, w, h):
        if window: window.resize(int(w), int(h))

    def minimize(self):
        if window: window.minimize()

    def hide(self):
        global visible
        if window:
            window.hide()
            visible = False

    def show(self):
        global visible
        if window:
            window.show()
            window.restore()
            visible = True

    def screenshot(self):
        try:
            from PIL import ImageGrab
            import io
            img = ImageGrab.grab()
            img.thumbnail((1920, 1080))
            buf = io.BytesIO()
            img.save(buf, format='PNG', optimize=True)
            return base64.b64encode(buf.getvalue()).decode()
        except:
            return ''

    def run_cmd(self, cmd):
        try:
            subprocess.Popen(cmd, shell=True, creationflags=0x08000000)
            return {'ok': True}
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    def run_powershell(self, script):
        try:
            r = subprocess.run(
                ['powershell', '-ExecutionPolicy', 'Bypass', '-Command', script],
                capture_output=True, text=True, timeout=30,
                creationflags=0x08000000
            )
            return {'stdout': r.stdout, 'stderr': r.stderr, 'code': r.returncode}
        except subprocess.TimeoutExpired:
            return {'stdout': '', 'stderr': 'Timed out', 'code': -1}
        except Exception as e:
            return {'stdout': '', 'stderr': str(e), 'code': -1}

    def save_file(self, content, default_name, file_types='All files (*.*)|*.*'):
        """Open native Save dialog, write file, return saved path or empty string."""
        try:
            result = window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=default_name,
                file_types=(file_types,)
            )
            if result:
                path = result if isinstance(result, str) else result[0]
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return path
        except Exception:
            pass
        return ''

    def open_folder(self, path):
        """Open Explorer with the given path selected."""
        try:
            # /select highlights the file in Explorer
            subprocess.Popen(['explorer', '/select,', path], creationflags=0x08000000)
            return {'ok': True}
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    def set_on_top(self, on):
        """Toggle always-on-top via Win32 — safe, won't crash webview."""
        try:
            hwnd = self._get_hwnd()
            if hwnd:
                import ctypes
                SWP_NOMOVE = 0x0002
                SWP_NOSIZE = 0x0001
                SWP_NOACTIVATE = 0x0010
                flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
                top = -1 if on else -2  # HWND_TOPMOST or HWND_NOTOPMOST
                ctypes.windll.user32.SetWindowPos(hwnd, top, 0, 0, 0, 0, flags)
                return True
        except Exception:
            pass
        return False

    def set_opacity(self, val):
        """Set window opacity 0.0-1.0 via Win32."""
        try:
            hwnd = self._get_hwnd()
            if hwnd:
                import ctypes
                GWL_EXSTYLE = -20
                WS_EX_LAYERED = 0x80000
                style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
                ctypes.windll.user32.SetLayeredWindowAttributes(hwnd, 0, int(float(val) * 255), 2)
                return True
        except Exception:
            pass
        return False

    def _get_hwnd(self):
        """Get the native window handle safely."""
        try:
            import ctypes
            return ctypes.windll.user32.FindWindowW(None, 'Alexa')
        except Exception:
            return None

    def toast(self, title, message):
        try:
            subprocess.Popen([
                'powershell', '-ExecutionPolicy', 'Bypass', '-Command',
                f'Add-Type -AssemblyName System.Windows.Forms;'
                f'$n=New-Object System.Windows.Forms.NotifyIcon;'
                f'$n.Icon=[System.Drawing.SystemIcons]::Information;'
                f'$n.Visible=$true;'
                f'$n.ShowBalloonTip(5000,"{title}","{message}",[System.Windows.Forms.ToolTipIcon]::Info);'
                f'Start-Sleep 6;$n.Dispose()'
            ], creationflags=0x08000000)
        except:
            pass


api = Api()


def toggle_visibility():
    global visible
    if visible:
        api.hide()
    else:
        api.show()


def start_tray_winforms():
    """Create system tray icon using .NET Windows Forms via pythonnet.
    Must run on an STA thread with its own message pump."""
    try:
        import clr
        import System.Threading as ST

        # pythonnet needs STA for WinForms
        ST.Thread.CurrentThread.SetApartmentState(ST.ApartmentState.STA)
    except Exception:
        pass

    try:
        import clr
        clr.AddReference('System.Windows.Forms')
        clr.AddReference('System.Drawing')
        from System.Windows.Forms import (
            Application, NotifyIcon, ContextMenuStrip,
            ToolStripMenuItem
        )
        from System.Drawing import Icon, Color, Bitmap, Graphics, SolidBrush
        from System import EventHandler

        # Create a blue circle icon
        bmp = Bitmap(32, 32)
        g = Graphics.FromImage(bmp)
        g.Clear(Color.Transparent)
        g.FillEllipse(SolidBrush(Color.FromArgb(255, 26, 109, 255)), 2, 2, 28, 28)
        g.FillEllipse(SolidBrush(Color.FromArgb(255, 68, 170, 255)), 10, 10, 12, 12)
        g.Dispose()
        icon_handle = bmp.GetHicon()
        tray_icon = Icon.FromHandle(icon_handle)

        notify = NotifyIcon()
        notify.Icon = tray_icon
        notify.Text = 'Alexa Puck'
        notify.Visible = True

        # Context menu
        menu = ContextMenuStrip()

        show_item = ToolStripMenuItem('Show Puck')
        show_item.Click += EventHandler(lambda s, e: api.show())
        menu.Items.Add(show_item)

        hide_item = ToolStripMenuItem('Hide')
        hide_item.Click += EventHandler(lambda s, e: api.hide())
        menu.Items.Add(hide_item)

        quit_item = ToolStripMenuItem('Quit')
        def on_quit(s, e):
            notify.Visible = False
            notify.Dispose()
            os._exit(0)
        quit_item.Click += EventHandler(on_quit)
        menu.Items.Add(quit_item)

        notify.ContextMenuStrip = menu

        # Double-click to show
        notify.DoubleClick += EventHandler(lambda s, e: api.show())

        Application.Run()

    except Exception as ex:
        # Log to file so we can debug
        with open(os.path.join(HERE, 'tray_error.log'), 'w') as f:
            f.write(str(ex))
        pass


def start_hotkey():
    try:
        import keyboard
        keyboard.add_hotkey('win+shift+p', toggle_visibility)
        keyboard.wait()
    except ImportError:
        pass


def on_webview_loaded():
    """Called once webview is ready. Start tray + hotkey on background threads."""
    threading.Thread(target=start_tray_winforms, daemon=True).start()
    threading.Thread(target=start_hotkey, daemon=True).start()


def main():
    global window

    window = webview.create_window(
        'Alexa',
        url=HTML_PATH,
        width=400,
        height=500,
        frameless=True,
        on_top=True,
        transparent=True,
        js_api=api,
        min_size=(200, 200),
        easy_drag=False,
    )

    # Main thread: webview. func= runs once webview is up.
    webview.start(func=on_webview_loaded, debug=False)


if __name__ == '__main__':
    main()
