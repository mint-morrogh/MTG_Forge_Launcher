import os
import sys
import platform
import shutil
import requests
import customtkinter as ctk
import threading
import tarfile
import bz2
import subprocess
import webbrowser
import tkinter as tk

# Set working directory to where the app/executable is located
_exe_path = os.path.dirname(os.path.abspath(sys.argv[0]))
# On macOS, if running from .app bundle, go to the directory containing the .app
# Path is: .../Forge Launcher.app/Contents/MacOS - need to go up 3 levels
if platform.system() == "Darwin" and ".app/Contents/MacOS" in _exe_path:
    _exe_path = os.path.dirname(os.path.dirname(os.path.dirname(_exe_path)))
os.chdir(_exe_path)

IS_WINDOWS = platform.system() == "Windows"
IS_MACOS = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"

# ============================================================================
# PATHS & ASSETS
# ============================================================================
if getattr(sys, 'frozen', False):
    base_path = sys._MEIPASS
else:
    base_path = os.path.dirname(__file__)

assets_path = os.path.join(base_path, "assets")
icon_path = os.path.join(assets_path, "mtg_icon.ico")
font_regular = os.path.join(assets_path, "fonts", "JetBrainsMono-Regular.ttf")
font_bold = os.path.join(assets_path, "fonts", "JetBrainsMono-Bold.ttf")

FONT_FAMILY = "JetBrains Mono"

if IS_WINDOWS:
    import ctypes
    try:
        ctypes.windll.gdi32.AddFontResourceW(font_regular)
        ctypes.windll.gdi32.AddFontResourceW(font_bold)
    except Exception:
        FONT_FAMILY = "Consolas"
elif IS_MACOS:
    try:
        from Cocoa import NSFont, NSFontManager
    except ImportError:
        pass
    FONT_FAMILY = "JetBrains Mono"

# ============================================================================
# THEME CONFIGURATION
# ============================================================================
COLORS = {
    "bg_dark": "#0a0a0b",
    "bg_card": "#141415",
    "bg_elevated": "#1a1a1c",
    "border": "#2a2a2d",
    "border_light": "#3a3a3d",
    "text_primary": "#fafafa",
    "text_secondary": "#888890",
    "text_dim": "#555560",
    "accent_green": "#22c55e",
    "accent_green_hover": "#16a34a",
    "accent_green_dim": "#166534",
    "accent_blue": "#3b82f6",
    "accent_blue_hover": "#2563eb",
    "accent_blue_dim": "#1d4ed8",
    "accent_red": "#ef4444",
    "accent_orange": "#f97316",
    "disabled": "#27272a",
    "disabled_text": "#52525b",
}

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


# ============================================================================
# UI COMPONENTS
# ============================================================================
class AnimatedProgressBar(ctk.CTkFrame):
    def __init__(self, parent, width=300, height=4, **kwargs):
        super().__init__(parent, width=width, height=height,
                        fg_color=COLORS["bg_elevated"], corner_radius=2, **kwargs)
        self.bar_width = width
        self.bar_height = height
        self.progress_inner = ctk.CTkFrame(self, width=0, height=height,
                                           fg_color=COLORS["accent_green"],
                                           corner_radius=2)
        self.progress_inner.place(x=0, y=0)
        self.is_animating = False
        self.progress_pos = 0
        self.segment_width = 60

    def start_indeterminate(self):
        self.is_animating = True
        self.progress_inner.configure(width=self.segment_width)
        self._animate_indeterminate()

    def stop(self):
        self.is_animating = False
        self.progress_inner.place(x=0, y=0)
        self.progress_inner.configure(width=0)

    def set_complete(self):
        self.is_animating = False
        self.progress_inner.configure(width=self.bar_width, fg_color=COLORS["accent_green"])
        self.progress_inner.place(x=0, y=0)

    def _animate_indeterminate(self):
        if not self.is_animating:
            return
        self.progress_pos += 4
        if self.progress_pos > self.bar_width:
            self.progress_pos = -self.segment_width
        self.progress_inner.place(x=self.progress_pos, y=0)
        self.after(30, self._animate_indeterminate)


class ModernButton(ctk.CTkButton):
    def __init__(self, parent, text, command, style="primary", **kwargs):
        styles = {
            "primary": {
                "fg_color": COLORS["accent_green"],
                "hover_color": COLORS["accent_green_hover"],
                "text_color": "#000000",
                "disabled_fg": COLORS["disabled"],
                "disabled_text": COLORS["disabled_text"],
            },
            "secondary": {
                "fg_color": COLORS["accent_blue"],
                "hover_color": COLORS["accent_blue_hover"],
                "text_color": "#ffffff",
                "disabled_fg": COLORS["disabled"],
                "disabled_text": COLORS["disabled_text"],
            },
        }

        style_config = styles.get(style, styles["primary"])
        self._style_config = style_config

        super().__init__(
            parent,
            text=text,
            command=command,
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            fg_color=style_config["fg_color"],
            hover_color=style_config["hover_color"],
            text_color=style_config["text_color"],
            text_color_disabled=style_config["disabled_text"],
            corner_radius=6,
            height=38,
            border_width=1,
            border_color=style_config["fg_color"],
            **kwargs
        )

    def set_enabled(self, enabled):
        if enabled:
            self.configure(
                state="normal",
                fg_color=self._style_config["fg_color"],
                border_color=self._style_config["fg_color"]
            )
        else:
            self.configure(
                state="disabled",
                fg_color=self._style_config["disabled_fg"],
                border_color=COLORS["border"]
            )


class StatusCard(ctk.CTkFrame):
    def __init__(self, parent, title, **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_card"], corner_radius=8,
                        border_width=1, border_color=COLORS["border"], **kwargs)
        self.title_label = ctk.CTkLabel(
            self,
            text=f"// {title}",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11),
            text_color=COLORS["text_secondary"]
        )
        self.title_label.pack(anchor="w", padx=16, pady=(12, 4))


# ============================================================================
# CORE FUNCTIONALITY
# ============================================================================
def get_java_download_url():
    if IS_WINDOWS:
        return "https://download.oracle.com/java/17/archive/jdk-17.0.12_windows-x64_bin.exe"
    elif IS_MACOS:
        if platform.machine() == "arm64":
            return "https://download.oracle.com/java/17/archive/jdk-17.0.12_macos-aarch64_bin.dmg"
        else:
            return "https://download.oracle.com/java/17/archive/jdk-17.0.12_macos-x64_bin.dmg"
    else:
        return "https://download.oracle.com/java/17/archive/jdk-17.0.12_linux-x64_bin.tar.gz"


def check_java_version():
    java_path = shutil.which("java")
    if not java_path:
        java_status_label.configure(
            text="Java 17+ required — click to download",
            text_color=COLORS["accent_red"],
            cursor="hand2"
        )
        java_indicator.configure(fg_color=COLORS["accent_red"])
        java_status_label.bind("<Button-1>", lambda e: start_java_download())
        return

    java_version_output = subprocess.run(["java", "-fullversion"], capture_output=True, text=True)
    if "version" not in java_version_output.stderr:
        java_status_label.configure(
            text="Java 17+ required — click to download",
            text_color=COLORS["accent_red"],
            cursor="hand2"
        )
        java_indicator.configure(fg_color=COLORS["accent_red"])
        java_status_label.bind("<Button-1>", lambda e: start_java_download())
        return

    java_version = java_version_output.stderr.split('"')[1].split(".")[0]
    if int(java_version) < 17:
        java_status_label.configure(
            text="Java 17+ required — click to download",
            text_color=COLORS["accent_red"],
            cursor="hand2"
        )
        java_indicator.configure(fg_color=COLORS["accent_red"])
        java_status_label.bind("<Button-1>", lambda e: start_java_download())
    else:
        java_status_label.configure(
            text=f"Java {java_version}",
            text_color=COLORS["accent_green"],
            cursor="arrow"
        )
        java_indicator.configure(fg_color=COLORS["accent_green"])
        java_status_label.unbind("<Button-1>")


def start_java_download():
    java_status_label.configure(text="Opening download...", text_color=COLORS["accent_orange"])
    java_indicator.configure(fg_color=COLORS["accent_orange"])
    webbrowser.open(get_java_download_url())
    java_status_label.configure(
        text="Install Java, then restart launcher",
        text_color=COLORS["accent_green"],
        cursor="arrow"
    )
    java_status_label.unbind("<Button-1>")


def extract_bz2(bz2_file_path):
    tar_file_path = bz2_file_path.replace('.bz2', '')
    with bz2.BZ2File(bz2_file_path, 'rb') as file:
        with open(tar_file_path, 'wb') as output:
            output.write(file.read())
    return tar_file_path


def extract_tar(tar_file_path, output_dir):
    with tarfile.open(tar_file_path, 'r') as tar:
        tar.extractall(path=output_dir)


def update_status(text, is_error=False, is_success=False):
    if is_error:
        color = COLORS["accent_red"]
    elif is_success:
        color = COLORS["accent_green"]
    else:
        color = COLORS["text_secondary"]
    status_label.configure(text=text, text_color=color)
    root.update_idletasks()


def download_and_extract():
    current_dir = os.getcwd()
    update_status("Fetching snapshot from GitHub...")

    github_api_url = "https://api.github.com/repos/Card-Forge/forge/releases/tags/daily-snapshots"
    try:
        response = requests.get(github_api_url, timeout=10)
        response.raise_for_status()
        release_data = response.json()

        bz2_link = None
        for asset in release_data.get("assets", []):
            if asset["browser_download_url"].endswith(".bz2"):
                bz2_link = asset["browser_download_url"]
                break

        if not bz2_link:
            update_status("Error: Snapshot not found in release", is_error=True)
            return

        update_status("Downloading snapshot...")
        bz2_file_path = os.path.join(current_dir, os.path.basename(bz2_link))
        with requests.get(bz2_link, stream=True) as bz2_response:
            bz2_response.raise_for_status()
            with open(bz2_file_path, 'wb') as f:
                for chunk in bz2_response.iter_content(chunk_size=8192):
                    f.write(chunk)

        update_status("Extracting snapshot...")
        bz2_filename = os.path.basename(bz2_file_path)
        tar_file_path = extract_bz2(bz2_file_path)
        extract_tar(tar_file_path, current_dir)
        os.remove(bz2_filename)
        os.remove(tar_file_path)
    except Exception as e:
        update_status(f"Error: {e}", is_error=True)


def download_and_extract_release():
    current_dir = os.getcwd()
    update_status("Fetching latest release...")

    release_api_url = "https://api.github.com/repos/Card-Forge/forge/releases/latest"
    response = requests.get(release_api_url, timeout=10)
    if response.status_code != 200:
        update_status("Error: Cannot access release page", is_error=True)
        return

    release_data = response.json()
    tar_bz2_url = None
    for asset in release_data.get("assets", []):
        if asset["browser_download_url"].endswith(".tar.bz2"):
            tar_bz2_url = asset["browser_download_url"]
            break

    if not tar_bz2_url:
        update_status("Error: Release archive not found", is_error=True)
        return

    update_status("Downloading release...")
    bz2_file_path = os.path.join(current_dir, os.path.basename(tar_bz2_url))
    with requests.get(tar_bz2_url, stream=True) as bz2_response:
        bz2_response.raise_for_status()
        with open(bz2_file_path, 'wb') as f:
            for chunk in bz2_response.iter_content(chunk_size=8192):
                f.write(chunk)

    update_status("Extracting release...")
    tar_file_path = extract_bz2(bz2_file_path)
    release_folder = os.path.join(current_dir, "Release")
    if not os.path.exists(release_folder):
        os.makedirs(release_folder)

    extract_tar(tar_file_path, release_folder)
    os.remove(bz2_file_path)
    os.remove(tar_file_path)


def update_button_states():
    forge_files_present = os.path.isfile("forge.cmd") and os.path.isfile("forge.sh")

    if forge_files_present:
        update_button.set_enabled(True)
        install_button.set_enabled(False)
    else:
        update_button.set_enabled(False)
        install_button.set_enabled(True)

    snapshot_jar_exists = any(
        file.startswith("forge-gui-desktop-") and file.endswith(".jar")
        for file in os.listdir(os.getcwd())
    )
    launch_snapshot_button.set_enabled(snapshot_jar_exists)

    release_dir = os.path.join(os.getcwd(), "Release")
    release_jar_exists = (
        os.path.exists(release_dir) and
        any(file.startswith("forge-gui-desktop-") and file.endswith(".jar") for file in os.listdir(release_dir))
    )
    launch_release_button.set_enabled(release_jar_exists)


def update_forge():
    try:
        progress_bar.start_indeterminate()
        launch_snapshot_button.set_enabled(False)
        launch_release_button.set_enabled(False)

        current_dir = os.getcwd()
        if not (os.path.isfile(os.path.join(current_dir, "forge.cmd")) and os.path.isfile(os.path.join(current_dir, "forge.sh"))):
            update_status("Error: Forge files not found in this directory", is_error=True)
            progress_bar.stop()
            return

        update_status("Creating backup...")

        backup_folder = os.path.join(current_dir, "Backup")
        if not os.path.exists(backup_folder):
            os.makedirs(backup_folder)

        release_folder = os.path.join(current_dir, "Release")
        if os.path.exists(release_folder):
            release_backup_folder = os.path.join(backup_folder, "Release")
            if os.path.exists(release_backup_folder):
                shutil.rmtree(release_backup_folder)
            shutil.move(release_folder, release_backup_folder)

        current_script = os.path.basename(sys.argv[0])
        # On macOS, also exclude the .app bundle folder
        exclude_items = ["Backup", current_script]
        if IS_MACOS and ".app/Contents/MacOS" in os.path.abspath(sys.argv[0]):
            # Get the .app folder name (e.g., "Forge Launcher.app")
            app_path = os.path.abspath(sys.argv[0])
            app_folder = app_path.split(".app/Contents/MacOS")[0] + ".app"
            exclude_items.append(os.path.basename(app_folder))
        for item in os.listdir(current_dir):
            item_path = os.path.join(current_dir, item)
            if item not in exclude_items:
                backup_path = os.path.join(backup_folder, os.path.basename(item_path))
                if os.path.exists(backup_path):
                    if os.path.isdir(backup_path):
                        shutil.rmtree(backup_path)
                    else:
                        os.remove(backup_path)
                shutil.move(item_path, backup_folder)

        download_and_extract()
        download_and_extract_release()

        progress_bar.set_complete()
        update_status("Update complete!", is_success=True)

    except Exception as e:
        update_status(f"Error: {e}", is_error=True)
        progress_bar.stop()

    finally:
        update_button_states()


def install_forge():
    try:
        progress_bar.start_indeterminate()

        current_dir = os.getcwd()
        backup_folder = os.path.join(current_dir, "Backup")
        if not os.path.exists(backup_folder):
            os.makedirs(backup_folder)

        download_and_extract()
        download_and_extract_release()

        progress_bar.set_complete()
        update_status("Installation complete!", is_success=True)
        update_button_states()
    except Exception as e:
        update_status(f"Error: {e}", is_error=True)
        progress_bar.stop()


def get_system_memory_mb():
    if IS_WINDOWS:
        try:
            total_memory_output = subprocess.run(
                ["wmic", "OS", "get", "TotalVisibleMemorySize", "/Value"],
                capture_output=True, text=True
            )
            if total_memory_output.returncode == 0 and "TotalVisibleMemorySize" in total_memory_output.stdout:
                total_memory_kb = int(total_memory_output.stdout.split("=")[1].strip())
                return total_memory_kb // 1024
        except Exception:
            pass
    elif IS_MACOS:
        try:
            result = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True, text=True
            )
            if result.returncode == 0:
                total_bytes = int(result.stdout.strip())
                return total_bytes // (1024 * 1024)
        except Exception:
            pass
    else:
        try:
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        total_kb = int(line.split()[1])
                        return total_kb // 1024
        except Exception:
            pass

    return 8192


def launch_forge_jar(jar_path, working_dir):
    java_path = shutil.which("java")
    if not java_path:
        update_status("Java not found in PATH", is_error=True)
        return False

    java_version_output = subprocess.run(["java", "-fullversion"], capture_output=True, text=True)
    if "version" not in java_version_output.stderr:
        update_status("Cannot determine Java version", is_error=True)
        return False
    java_version = java_version_output.stderr.split('"')[1].split(".")[0]
    if int(java_version) < 17:
        update_status(f"Java {java_version} unsupported, need 17+", is_error=True)
        return False

    total_memory_mb = get_system_memory_mb()
    heap_memory_mb = min(total_memory_mb // 2, 32768)

    java_command = [
        "java",
        f"-Xmx{heap_memory_mb}m",
        "--add-opens", "java.desktop/java.beans=ALL-UNNAMED",
        "--add-opens", "java.desktop/javax.swing.border=ALL-UNNAMED",
        "--add-opens", "java.desktop/javax.swing.event=ALL-UNNAMED",
        "--add-opens", "java.desktop/sun.swing=ALL-UNNAMED",
        "--add-opens", "java.desktop/java.awt.image=ALL-UNNAMED",
        "--add-opens", "java.desktop/java.awt.color=ALL-UNNAMED",
        "--add-opens", "java.desktop/sun.awt.image=ALL-UNNAMED",
        "--add-opens", "java.desktop/javax.swing=ALL-UNNAMED",
        "--add-opens", "java.desktop/java.awt=ALL-UNNAMED",
        "--add-opens", "java.base/java.util=ALL-UNNAMED",
        "--add-opens", "java.base/java.lang=ALL-UNNAMED",
        "--add-opens", "java.base/java.lang.reflect=ALL-UNNAMED",
        "--add-opens", "java.base/java.text=ALL-UNNAMED",
        "--add-opens", "java.desktop/java.awt.font=ALL-UNNAMED",
        "--add-opens", "java.base/jdk.internal.misc=ALL-UNNAMED",
        "--add-opens", "java.base/sun.nio.ch=ALL-UNNAMED",
        "--add-opens", "java.base/java.nio=ALL-UNNAMED",
        "--add-opens", "java.base/java.math=ALL-UNNAMED",
        "--add-opens", "java.base/java.util.concurrent=ALL-UNNAMED",
        "--add-opens", "java.base/java.net=ALL-UNNAMED",
        "-Dio.netty.tryReflectionSetAccessible=true",
        "-Dfile.encoding=UTF-8",
        "-jar", jar_path
    ]

    if IS_WINDOWS:
        subprocess.Popen(java_command, cwd=working_dir, creationflags=subprocess.DETACHED_PROCESS)
    else:
        subprocess.Popen(
            java_command,
            cwd=working_dir,
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

    return True


def launch_snapshot():
    try:
        current_dir = os.getcwd()

        forge_jar = None
        for file in os.listdir(current_dir):
            if file.startswith("forge-gui-desktop-") and file.endswith(".jar"):
                forge_jar = file
                break
        if not forge_jar:
            update_status("Snapshot JAR not found", is_error=True)
            return

        update_status("Launching snapshot...")
        if launch_forge_jar(forge_jar, current_dir):
            os._exit(0)
    except Exception as e:
        update_status(f"Launch error: {e}", is_error=True)


def launch_release():
    try:
        current_dir = os.getcwd()
        release_dir = os.path.join(current_dir, "Release")

        if not os.path.exists(release_dir):
            update_status("Release directory not found", is_error=True)
            return

        forge_jar = None
        for file in os.listdir(release_dir):
            if file.startswith("forge-gui-desktop-") and file.endswith(".jar"):
                forge_jar = os.path.join(release_dir, file)
                break
        if not forge_jar:
            update_status("Release JAR not found", is_error=True)
            return

        update_status("Launching release...")
        if launch_forge_jar(forge_jar, release_dir):
            os._exit(0)
    except Exception as e:
        update_status(f"Launch error: {e}", is_error=True)


def start_update():
    update_thread = threading.Thread(target=update_forge, daemon=True)
    update_thread.start()


def start_install():
    install_thread = threading.Thread(target=install_forge, daemon=True)
    install_thread.start()


def start_launch_snapshot():
    launch_thread = threading.Thread(target=launch_snapshot, daemon=True)
    launch_thread.start()


def start_launch_release():
    launch_thread = threading.Thread(target=launch_release, daemon=True)
    launch_thread.start()


# ============================================================================
# GUI SETUP
# ============================================================================
root = ctk.CTk()
root.title("Forge Launcher")
root.geometry("480x520")
root.configure(fg_color=COLORS["bg_dark"])
root.resizable(False, False)

if IS_WINDOWS and os.path.exists(icon_path):
    root.iconbitmap(icon_path)

header_frame = ctk.CTkFrame(root, fg_color="transparent")
header_frame.pack(fill="x", padx=24, pady=(24, 0))

title_label = ctk.CTkLabel(
    header_frame,
    text="FORGE LAUNCHER",
    font=ctk.CTkFont(family=FONT_FAMILY, size=20, weight="bold"),
    text_color=COLORS["text_primary"]
)
title_label.pack(anchor="w")

subtitle_label = ctk.CTkLabel(
    header_frame,
    text="// MTG Forge Updater & Launchpad",
    font=ctk.CTkFont(family=FONT_FAMILY, size=12),
    text_color=COLORS["text_primary"]
)
subtitle_label.pack(anchor="w", pady=(2, 0))

divider1 = ctk.CTkFrame(root, height=1, fg_color=COLORS["border"])
divider1.pack(fill="x", padx=24, pady=(16, 0))

content_frame = ctk.CTkFrame(root, fg_color="transparent")
content_frame.pack(fill="both", expand=True, padx=24, pady=16)

forge_detected = os.path.isfile("forge.sh")
if forge_detected:
    directory_status_text = "Forge directory detected"
    directory_status_color = COLORS["accent_green"]
else:
    directory_status_text = "Place this launcher in your Forge directory before use."
    directory_status_color = COLORS["accent_orange"]

directory_status_label = ctk.CTkLabel(
    content_frame,
    text=directory_status_text,
    font=ctk.CTkFont(family=FONT_FAMILY, size=12),
    text_color=directory_status_color,
    wraplength=420
)
directory_status_label.pack(anchor="w", pady=(0, 16))

manage_card = StatusCard(content_frame, "Manage")
manage_card.pack(fill="x", pady=(0, 12))

manage_buttons_frame = ctk.CTkFrame(manage_card, fg_color="transparent")
manage_buttons_frame.pack(fill="x", padx=16, pady=(4, 16))

update_button = ModernButton(manage_buttons_frame, "Update", start_update, style="primary", width=140)
update_button.pack(side="left", padx=(0, 8))

install_button = ModernButton(manage_buttons_frame, "Install", start_install, style="primary", width=140)
install_button.pack(side="left")

launch_card = StatusCard(content_frame, "Launch")
launch_card.pack(fill="x", pady=(0, 12))

launch_buttons_frame = ctk.CTkFrame(launch_card, fg_color="transparent")
launch_buttons_frame.pack(fill="x", padx=16, pady=(4, 16))

launch_snapshot_button = ModernButton(launch_buttons_frame, "Snapshot", start_launch_snapshot, style="primary", width=140)
launch_snapshot_button.pack(side="left", padx=(0, 8))

launch_release_button = ModernButton(launch_buttons_frame, "Release", start_launch_release, style="primary", width=140)
launch_release_button.pack(side="left")

progress_bar = AnimatedProgressBar(content_frame, width=432)
progress_bar.pack(fill="x", pady=(4, 8))

status_label = ctk.CTkLabel(
    content_frame,
    text="",
    font=ctk.CTkFont(family=FONT_FAMILY, size=11),
    text_color=COLORS["text_secondary"],
    wraplength=420
)
status_label.pack(anchor="w")

divider2 = ctk.CTkFrame(root, height=1, fg_color=COLORS["border"])
divider2.pack(fill="x", padx=24, pady=(0, 0), side="bottom")

footer_frame = ctk.CTkFrame(root, fg_color="transparent", height=40)
footer_frame.pack(fill="x", padx=24, pady=(0, 16), side="bottom")
footer_frame.pack_propagate(False)

java_status_frame = ctk.CTkFrame(footer_frame, fg_color="transparent")
java_status_frame.pack(side="right", pady=8)

java_indicator = ctk.CTkFrame(java_status_frame, width=8, height=8, corner_radius=4,
                              fg_color=COLORS["text_dim"])
java_indicator.pack(side="left", padx=(0, 6))

java_status_label = ctk.CTkLabel(
    java_status_frame,
    text="Checking Java...",
    font=ctk.CTkFont(family=FONT_FAMILY, size=11),
    text_color=COLORS["text_dim"],
    cursor="arrow"
)
java_status_label.pack(side="left")

version_label = ctk.CTkLabel(
    footer_frame,
    text="v2.0",
    font=ctk.CTkFont(family=FONT_FAMILY, size=11),
    text_color=COLORS["text_dim"]
)
version_label.pack(side="left", pady=8)

update_button_states()
check_java_version()
root.mainloop()
