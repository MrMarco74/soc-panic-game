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
    SwitchButton, CardWidget, ComboBox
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

class LLMSignals(QObject):
    log_message = Signal(str)
    status_result = Signal(dict)
    models_result = Signal(list)
    action_finished = Signal(bool, str)

class LLMWorker(QThread):
    def __init__(self, action: str, model_name: str = ""):
        super().__init__()
        self.action = action
        self.model_name = model_name
        self.signals = LLMSignals()
        self.deployer = Deployer(str(Path(__file__).parent.parent))

    def run(self):
        try:
            if self.action == 'refresh':
                status_res = self.deployer.get_llm_status()
                self.signals.status_result.emit(status_res)
                models_res = self.deployer.list_llm_models()
                self.signals.models_result.emit(models_res)
                self.signals.action_finished.emit(True, "Refresh status")
            elif self.action == 'start':
                success = self.deployer.start_llm()
                self.signals.action_finished.emit(success, "Start LLM")
            elif self.action == 'stop':
                success = self.deployer.stop_llm()
                self.signals.action_finished.emit(success, "Stop LLM")
            elif self.action == 'load':
                success = self.deployer.load_llm_model(self.model_name)
                self.signals.action_finished.emit(success, f"Load Model {self.model_name}")
        except Exception as e:
            self.signals.log_message.emit(f"Error: {str(e)}")
            self.signals.action_finished.emit(False, str(e))

class LLMControlWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("llm_control")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(30, 30, 30, 30)

        # Header
        self.title_layout = QHBoxLayout()
        self.title_label = SubtitleLabel("LLM Control Center (gpuhost)", self)
        
        self.refresh_btn = PushButton("🔄 Refresh Status", self)
        self.refresh_btn.setFixedWidth(160)
        
        self.title_layout.addWidget(self.title_label)
        self.title_layout.addStretch(1)
        self.title_layout.addWidget(self.refresh_btn)
        self.layout.addLayout(self.title_layout)
        
        # Status Label
        self.status_label = BodyLabel("Status: Unknown - Model: Unknown", self)
        self.layout.addWidget(self.status_label)
        self.layout.addSpacing(20)

        # Controls Card
        self.controls_card = CardWidget(self)
        self.controls_layout = QHBoxLayout(self.controls_card)
        
        self.start_btn = PrimaryPushButton("🚀 Start Server", self.controls_card)
        self.start_btn.setIcon(FIF.PLAY)
        
        self.stop_btn = PushButton("🛑 Stop Server", self.controls_card)
        self.stop_btn.setIcon(FIF.CLOSE)

        self.model_combo = ComboBox(self.controls_card)
        self.model_combo.setPlaceholderText("Select Model...")
        self.model_combo.setMinimumWidth(200)

        self.load_btn = PushButton("💾 Load Model", self.controls_card)
        self.load_btn.setIcon(FIF.DOCUMENT)

        self.controls_layout.addWidget(self.start_btn)
        self.controls_layout.addWidget(self.stop_btn)
        self.controls_layout.addSpacing(30)
        self.controls_layout.addWidget(self.model_combo)
        self.controls_layout.addWidget(self.load_btn)
        self.controls_layout.addStretch(1)
        
        self.layout.addWidget(self.controls_card)

        # Log
        self.layout.addSpacing(20)
        self.log_header_layout = QHBoxLayout()
        self.log_label = BodyLabel("LLM Environment Log", self)
        self.clear_btn = PushButton("Clear Log", self)
        self.clear_btn.setIcon(FIF.DELETE)
        self.clear_btn.setFixedWidth(120)
        
        self.log_header_layout.addWidget(self.log_label)
        self.log_header_layout.addStretch(1)
        self.log_header_layout.addWidget(self.clear_btn)
        self.layout.addLayout(self.log_header_layout)

        self.log_view = TextEdit(self)
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText("LLM interactions will be logged here...")
        self.log_view.setFontPointSize(10)
        self.layout.addWidget(self.log_view)

        # Connections
        self.refresh_btn.clicked.connect(self.fetch_status)
        self.start_btn.clicked.connect(lambda: self.run_action('start'))
        self.stop_btn.clicked.connect(lambda: self.run_action('stop'))
        self.load_btn.clicked.connect(self.load_model)
        self.clear_btn.clicked.connect(self.log_view.clear)

        # Initial fetch
        self.fetch_status()

    def log(self, text: str):
        self.log_view.append(text)
        self.log_view.verticalScrollBar().setValue(self.log_view.verticalScrollBar().maximum())

    def run_action(self, action: str, model_name: str = ""):
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.load_btn.setEnabled(False)
        self.refresh_btn.setEnabled(False)

        self.worker = LLMWorker(action, model_name)
        self.worker.signals.log_message.connect(self.log)
        self.worker.signals.status_result.connect(self.on_status_result)
        self.worker.signals.models_result.connect(self.on_models_result)
        self.worker.signals.action_finished.connect(self.on_action_finished)
        self.worker.start()

    def fetch_status(self):
        self.run_action('refresh')

    def load_model(self):
        model = self.model_combo.currentText()
        if model:
            self.log(f"Loading '{model}'...")
            self.run_action('load', model)
        else:
            self.log("No model selected.")

    def on_status_result(self, res: dict):
        active = res.get('active', False)
        model = res.get('model', 'Unknown')
        status_text = "🟢 Running" if active else "🔴 Stopped"
        self.status_label.setText(f"Status: {status_text}   |   Current Model: {model}")
        self._enable_buttons()

    def on_models_result(self, models: list):
        current_text = self.model_combo.currentText()
        self.model_combo.clear()
        self.model_combo.addItems(models)
        if current_text in models:
            self.model_combo.setCurrentText(current_text)
        self._enable_buttons()

    def on_action_finished(self, success: bool, msg: str):
        self._enable_buttons()
        if success:
            self.log(f"✅ {msg} succeeded.")
        else:
            self.log(f"❌ {msg} failed.")
        
        # refresh status after action
        if self.worker.action != 'refresh':
            # Run status check after an action completes (but safely in event loop to avoid infinite loop)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(500, self.fetch_status)

    def _enable_buttons(self):
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
        self.load_btn.setEnabled(True)
        self.refresh_btn.setEnabled(True)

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
        self.llm_interface = LLMControlWidget(self)
        
        self.init_navigation()
        self.resize(1100, 800)

    def init_navigation(self):
        self.addSubInterface(self.remote_interface, FIF.CLOUD, "Remote Deploy")
        self.addSubInterface(self.local_interface, FIF.DEVELOPER_TOOLS, "Local Instance")
        self.addSubInterface(self.llm_interface, FIF.CONNECT, "LLM Control Center")
        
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
