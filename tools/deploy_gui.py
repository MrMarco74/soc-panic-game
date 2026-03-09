#!/usr/bin/env python3
"""
SOC-PANIC Digital Deployment Manager - Fluent UI
Focused strictly on remote deployment and local instance management.
"""
import sys
import os
import subprocess
from pathlib import Path
from typing import Optional, Callable

from PySide6.QtGui import QIcon, QDesktopServices
from PySide6.QtCore import Qt, QSize, Signal, QObject, QThread, QUrl
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFrame

from qfluentwidgets import (
    NavigationInterface, NavigationItemPosition, FluentWindow,
    SubtitleLabel, BodyLabel, PrimaryPushButton, PushButton,
    TextEdit, setTheme, Theme, FluentIcon as FIF, InfoBar, InfoBarPosition,
    SwitchButton, CardWidget
)

# Add tools dir to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir))

from release_lib.deployer import Deployer

class LogSignals(QObject):
    log_message = Signal(str)
    finished = Signal(bool)

class DeploymentWorker(QThread):
    def __init__(self, mode: str, dry_run: bool):
        super().__init__()
        self.mode = mode # 'remote', 'local', or 'local_stop'
        self.dry_run = dry_run
        self.signals = LogSignals()
        self.project_root = Path(__file__).parent.parent
        self.deployer = Deployer(str(self.project_root))

    def run(self):
        try:
            if self.mode == 'remote':
                success = self.deployer.deploy_remote(
                    target='prod', 
                    dry_run=self.dry_run, 
                    log_callback=self.signals.log_message.emit
                )
            elif self.mode == 'local':
                success = self.deployer.deploy_local(
                    dry_run=self.dry_run, 
                    log_callback=self.signals.log_message.emit
                )
            elif self.mode == 'local_stop':
                success = self.deployer.stop_local(
                    dry_run=self.dry_run, 
                    log_callback=self.signals.log_message.emit
                )
            
            self.signals.finished.emit(success)
        except Exception as e:
            self.signals.log_message.emit(f"Critical Error: {str(e)}")
            self.signals.finished.emit(False)

class LogStreamWorker(QThread):
    log_message = Signal(str)

    def __init__(self, deployer: Deployer, target: str):
        super().__init__()
        self.deployer = deployer
        self.target = target
        self._process: Optional[subprocess.Popen] = None
        self._running = True

    def run(self):
        self._process = self.deployer.stream_logs(self.target)
        if not self._process or not self._process.stdout:
            self.log_message.emit("❌ Failed to start log stream.")
            return

        for line in self._process.stdout:
            if not self._running:
                break
            self.log_message.emit(line.strip())
        
        if self._process:
            self._process.terminate()

    def stop(self):
        self._running = False
        if self._process:
            self._process.terminate()
        self.wait()

class DeploymentWidget(QFrame):
    def __init__(self, title: str, mode: str, url: str, parent=None):
        super().__init__(parent=parent)
        self.setObjectName(mode)
        self.mode = mode
        self.target = 'local' if mode == 'local' else 'prod'
        self.url = url
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(30, 30, 30, 30)
        
        self.deployer = Deployer(str(Path(__file__).parent.parent))
        self.log_stream_worker: Optional[LogStreamWorker] = None
        
        # Header
        self.title_layout = QHBoxLayout()
        self.title_label = SubtitleLabel(title, self)
        
        self.launch_btn = PushButton("🎮 Open Game", self)
        self.launch_btn.setIcon(FIF.GLOBE)
        self.launch_btn.setFixedWidth(150)
        
        self.title_layout.addWidget(self.title_label)
        self.title_layout.addStretch(1)
        self.title_layout.addWidget(self.launch_btn)
        self.layout.addLayout(self.title_layout)
        
        # Description
        desc = "Full pipeline: Build -> Compress -> Transfer -> Load -> Deploy" if mode == "remote" else "Local: Build -> Start Containers"
        self.desc_label = BodyLabel(desc, self)
        self.layout.addWidget(self.desc_label)
        
        self.layout.addSpacing(20)

        # Controls Card
        self.controls_card = CardWidget(self)
        self.controls_layout = QHBoxLayout(self.controls_card)
        
        self.action_btn = PrimaryPushButton(
            "🚀 Deploy to Production" if mode == "remote" else "🏠 Start Local Instance", 
            self.controls_card
        )
        self.action_btn.setIcon(FIF.SEND if mode == "remote" else FIF.HOME)
        
        self.stop_btn = PushButton("🛑 Stop Local Instance", self.controls_card)
        self.stop_btn.setIcon(FIF.CLOSE)
        if mode == "remote":
            self.stop_btn.hide()
        
        self.stream_btn = PushButton("📋 Stream Logs", self.controls_card)
        self.stream_btn.setCheckable(True)
        self.stream_btn.setIcon(FIF.DOCUMENT)

        self.dry_run_switch = SwitchButton(self.controls_card)
        self.dry_run_label = BodyLabel("Dry Run (Safe Mode)", self.controls_card)
        
        self.controls_layout.addWidget(self.action_btn)
        if mode == "local":
            self.controls_layout.addWidget(self.stop_btn)
        
        self.controls_layout.addWidget(self.stream_btn)
        self.controls_layout.addSpacing(40)
        self.controls_layout.addWidget(self.dry_run_switch)
        self.controls_layout.addWidget(self.dry_run_label)
        self.controls_layout.addStretch(1)
        
        self.layout.addWidget(self.controls_card)
        
        # Log
        self.layout.addSpacing(20)
        self.log_header_layout = QHBoxLayout()
        self.log_label = BodyLabel("Environment Log", self)
        self.clear_btn = PushButton("Clear Log", self)
        self.clear_btn.setIcon(FIF.DELETE)
        self.clear_btn.setFixedWidth(120)
        
        self.log_header_layout.addWidget(self.log_label)
        self.log_header_layout.addStretch(1)
        self.log_header_layout.addWidget(self.clear_btn)
        self.layout.addLayout(self.log_header_layout)
        
        self.log_view = TextEdit(self)
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText("Logs will appear here...")
        self.log_view.setFontPointSize(10)
        self.layout.addWidget(self.log_view)

        # Connect
        self.action_btn.clicked.connect(self.start_deployment)
        self.stop_btn.clicked.connect(self.stop_deployment)
        self.stream_btn.clicked.connect(self.toggle_stream)
        self.clear_btn.clicked.connect(self.log_view.clear)
        self.launch_btn.clicked.connect(self.open_game)

    def log(self, text: str):
        self.log_view.append(text)
        # Scroll to bottom
        self.log_view.verticalScrollBar().setValue(self.log_view.verticalScrollBar().maximum())

    def open_game(self):
        QDesktopServices.openUrl(QUrl(self.url))

    def toggle_stream(self):
        if self.stream_btn.isChecked():
            self.start_stream()
        else:
            self.stop_stream()

    def start_stream(self):
        self.log(f"\n📡 Attaching to log stream ({self.target})...")
        self.log_stream_worker = LogStreamWorker(self.deployer, self.target)
        self.log_stream_worker.log_message.connect(self.log)
        self.log_stream_worker.start()
        self.stream_btn.setText("⏹ Stop Streaming")

    def stop_stream(self):
        if self.log_stream_worker:
            self.log_stream_worker.stop()
            self.log_stream_worker = None
        self.stream_btn.setText("📋 Stream Logs")
        self.log("\n📡 Log stream detached.")

    def start_deployment(self):
        self._run_worker(self.mode)

    def stop_deployment(self):
        self._run_worker("local_stop")

    def _run_worker(self, mode: str):
        dry_run = self.dry_run_switch.isChecked()
        self.log(f"\n--- Starting {mode} operation (Dry Run: {dry_run}) ---")
        
        self.action_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        
        self.worker = DeploymentWorker(mode, dry_run)
        self.worker.signals.log_message.connect(self.log)
        self.worker.signals.finished.connect(self.on_finished)
        self.worker.start()

    def on_finished(self, success: bool):
        self.action_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
        status = "✅ Operation Successful" if success else "❌ Operation Failed"
        self.log(f"\n{status}")
        
        if success:
            InfoBar.success(
                title="Success",
                content="Operation completed successfully",
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=4000,
                parent=self.window()
            )
        else:
            InfoBar.error(
                title="Error",
                content="Operation failed. Check log for details.",
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=4000,
                parent=self.window()
            )

class Window(FluentWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SOC-PANIC Release Manager - Deployment")
        self.setWindowIcon(QIcon(str(Path(__file__).parent / "release_icon.png")))
        
        setTheme(Theme.DARK)
        
        # URLs
        remote_url = "https://digital.soc-panic.de"
        local_url = "http://localhost:8001"
        
        # Interfaces
        self.remote_interface = DeploymentWidget("Remote Deployment", "remote", remote_url, self)
        self.local_interface = DeploymentWidget("Local Instance", "local", local_url, self)
        
        self.init_navigation()
        self.resize(1100, 800)

    def init_navigation(self):
        self.addSubInterface(self.remote_interface, FIF.CLOUD, "Remote Deploy")
        self.addSubInterface(self.local_interface, FIF.DEVELOPER_TOOLS, "Local Instance")
        
        self.navigationInterface.addSeparator()
        self.navigationInterface.addItem(
            routeKey="help",
            icon=FIF.HELP,
            text="Help",
            onClick=lambda: InfoBar.info("Info", "This tool wraps manual_deploy.sh for the release manager.", parent=self),
            position=NavigationItemPosition.BOTTOM
        )

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setDesktopFileName("soc-panic-deployment")
    w = Window()
    w.show()
    app.exec()
