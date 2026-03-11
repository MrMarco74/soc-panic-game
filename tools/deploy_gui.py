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

import collections
import time
from PySide6.QtGui import QIcon, QDesktopServices, QPainter, QColor, QPen, QBrush, QFont
from PySide6.QtCore import Qt, QSize, Signal, QObject, QThread, QUrl, QTimer, QPointF
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFrame, QGridLayout

# ──────────────────────────────────────────────────
# Monitoring Widgets
# ──────────────────────────────────────────────────

class ResourceChart(QWidget):
    def __init__(self, title: str, unit: str, color: QColor, max_val: Optional[float] = None, parent=None):
        super().__init__(parent=parent)
        self.title = title
        self.unit = unit
        self.color = color
        self.max_val = max_val
        self.history = collections.deque(maxlen=120)  # 10 mins @ 5s
        self.setMinimumSize(300, 180)

    def add_point(self, value: float, total: Optional[float] = None):
        if total: self.max_val = total
        self.history.append((time.time(), value))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        w, h = self.width(), self.height()
        
        # Background
        painter.fillRect(0, 0, w, h, QColor(30, 30, 34))
        
        # Margins
        ml, mr, mt, mb = 45, 10, 25, 20
        gw, gh = w - ml - mr, h - mt - mb
        if gw < 10 or gh < 10: return

        # Grid & Labels
        painter.setPen(QPen(QColor(255, 255, 255, 20), 1))
        painter.setFont(QFont("sans-serif", 8))
        
        y_max = self.max_val if self.max_val else (max(v for t, v in self.history) if self.history else 100)
        if y_max == 0: y_max = 1

        for i in range(5):
            y_pos = mt + gh - (i / 4) * gh
            painter.drawLine(ml, y_pos, ml + gw, y_pos)
            val = y_max * i / 4
            painter.setPen(QColor(150, 150, 150, 200))
            label = f"{int(val)}" if self.unit != "GB" else f"{val:.1f}"
            painter.drawText(5, int(y_pos + 4), label)
            painter.setPen(QPen(QColor(255, 255, 255, 20), 1))

        if not self.history:
            painter.setPen(QColor(100, 100, 100))
            painter.drawText(ml + 20, mt + 20, "Warte auf Daten...")
            return

        # Plot
        now = time.time()
        t_min = now - 600 # 10 mins
        t_max = now
        
        points = []
        for ts, val in self.history:
            if ts < t_min: continue
            x = ml + ((ts - t_min) / (600)) * gw
            y = mt + gh - (val / y_max) * gh
            points.append(QPointF(x, y))

        if len(points) < 2: return

        # Fill
        path = [QPointF(points[0].x(), mt + gh)] + points + [QPointF(points[-1].x(), mt + gh)]
        fill_color = QColor(self.color)
        fill_color.setAlpha(40)
        painter.setBrush(QBrush(fill_color))
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(path)

        # Line
        pen = QPen(self.color, 2)
        painter.setPen(pen)
        for i in range(len(points) - 1):
            painter.drawLine(points[i], points[i+1])

        # Title & Current Value
        painter.setPen(QColor(200, 200, 200))
        painter.setFont(QFont("sans-serif", 10, QFont.Bold))
        painter.drawText(ml, mt - 8, self.title)
        
        cur_val = self.history[-1][1]
        cur_txt = f"{cur_val:.1f} {self.unit}" if self.unit == "GB" else f"{int(cur_val)} {self.unit}"
        painter.setPen(self.color)
        painter.drawText(w - 80, mt - 8, cur_txt)

# ──────────────────────────────────────────────────
# Workers
# ──────────────────────────────────────────────────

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

class TelemetrySignals(QObject):
    data_received = Signal(dict)

class TelemetryWorker(QThread):
    def __init__(self, deployer: Deployer):
        super().__init__()
        self.deployer = deployer
        self.signals = TelemetrySignals()
        self._running = True

    def run(self):
        # We need to track previous CPU jiffies to calc percentage
        prev_cpu = None
        while self._running:
            data = self.deployer.get_remote_telemetry()
            if data:
                # Calculate CPU % if we have previous data
                if prev_cpu:
                    dt = data["cpu_total_j"] - prev_cpu[0]
                    di = data["cpu_idle_j"] - prev_cpu[1]
                    data["cpu_pct"] = ((dt - di) / dt * 100) if dt else 0
                else:
                    data["cpu_pct"] = 0
                prev_cpu = (data["cpu_total_j"], data["cpu_idle_j"])
                self.signals.data_received.emit(data)
            time.sleep(5)

    def stop(self):
        self._running = False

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

        # ──────────────────────────────────────────────────
        # Monitor Dashboard (2x2 Grid)
        # ──────────────────────────────────────────────────
        self.monitor_grid = QGridLayout()
        self.monitor_grid.setSpacing(15)
        
        self.chart_gpu = ResourceChart("GPU Utilization", "%", QColor(0, 255, 127), 100)
        self.chart_vram = ResourceChart("VRAM usage", "MB", QColor(0, 191, 255))
        self.chart_cpu = ResourceChart("CPU Load", "%", QColor(255, 165, 0), 100)
        self.chart_ram = ResourceChart("RAM usage", "GB", QColor(138, 43, 226))
        
        self.monitor_grid.addWidget(self.chart_gpu, 0, 0)
        self.monitor_grid.addWidget(self.chart_vram, 0, 1)
        self.monitor_grid.addWidget(self.chart_cpu, 1, 0)
        self.monitor_grid.addWidget(self.chart_ram, 1, 1)
        
        self.layout.addLayout(self.monitor_grid)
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

        # Telemetry Worker
        self.deployer = Deployer(str(Path(__file__).parent.parent))
        self.telemetry_worker = TelemetryWorker(self.deployer)
        self.telemetry_worker.signals.data_received.connect(self.update_telemetry)
        self.telemetry_worker.start()

        # Connections
        self.refresh_btn.clicked.connect(self.fetch_status)
        self.start_btn.clicked.connect(lambda: self.run_action('start'))
        self.stop_btn.clicked.connect(lambda: self.run_action('stop'))
        self.load_btn.clicked.connect(self.load_model)
        self.clear_btn.clicked.connect(self.log_view.clear)

        # Initial fetch
        self.fetch_status()

    def update_telemetry(self, data: dict):
        self.chart_gpu.add_point(data["gpu"])
        self.chart_vram.add_point(data["vram_used"], data["vram_total"])
        self.chart_cpu.add_point(data["cpu_pct"])
        self.chart_ram.add_point(data["ram_used"] / (1024**3), data["ram_total"] / (1024**3))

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
