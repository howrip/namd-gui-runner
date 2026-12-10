# namd_runner_v11.py (portable version)
import sys
import os
import re
import datetime
import tempfile
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLineEdit, QLabel,
                             QFileDialog, QPlainTextEdit, QMessageBox, QSpinBox,
                             QProgressBar, QDialog, QTextEdit)
from PyQt6.QtCore import QProcess


def get_base_dir():
    """Возвращает папку, где лежит бинарник (или скрипт)."""
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
        # PyInstaller --onedir может положить бинарник в _internal
        if os.path.basename(base) == "_internal":
            base = os.path.dirname(base)
        return base
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()


class ScriptEditorDialog(QDialog):
    """Диалоговое окно с текстовым редактором для конфига NAMD."""
    def __init__(self, parent=None, initial_text=""):
        super().__init__(parent)
        self.setWindowTitle("Редактор скрипта NAMD")
        self.resize(800, 600)
        layout = QVBoxLayout(self)
        self.text_edit = QTextEdit()
        self.text_edit.setPlainText(initial_text)
        font = self.text_edit.font()
        font.setFamily("Monospace")
        font.setPointSize(11)
        self.text_edit.setFont(font)
        layout.addWidget(self.text_edit)

        btn_layout = QHBoxLayout()
        self.btn_save = QPushButton("Сохранить")
        self.btn_save_as = QPushButton("Сохранить как...")
        self.btn_cancel = QPushButton("Отмена")
        btn_layout.addWidget(self.btn_save)
        btn_layout.addWidget(self.btn_save_as)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

        self.btn_save.clicked.connect(self.accept)
        self.btn_save_as.clicked.connect(self.save_as)
        self.btn_cancel.clicked.connect(self.reject)

        self.saved_path = None

    def save_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить конфиг как", filter="NAMD config (*.conf *.namd *.inp);;All files (*)"
        )
        if path:
            self.saved_path = path
            self.accept()

    def get_text(self):
        return self.text_edit.toPlainText()

    def get_saved_path(self):
        return self.saved_path


class NamdRunner(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NAMD GUI Runner v11 (Portable)")
        self.resize(950, 900)

        self.total_steps = None
        self.current_step = 0

        # Процессы
        self.namd_process = QProcess(self)
        self.namd_process.readyReadStandardOutput.connect(lambda: self.log_stdout(self.namd_process, "NAMD"))
        self.namd_process.readyReadStandardError.connect(lambda: self.log_stderr(self.namd_process, "NAMD"))
        self.namd_process.finished.connect(self.namd_finished)

        self.view_process = QProcess(self)
        self.view_process.readyReadStandardOutput.connect(lambda: self.log_stdout(self.view_process, "vmd"))
        self.view_process.readyReadStandardError.connect(lambda: self.log_stderr(self.view_process, "vmd"))
        self.view_process.finished.connect(lambda code, st: self.finish_external("vmd", code))

        self.plot_process = QProcess(self)
        self.plot_process.readyReadStandardOutput.connect(lambda: self.log_stdout(self.plot_process, "plot"))
        self.plot_process.readyReadStandardError.connect(lambda: self.log_stderr(self.plot_process, "plot"))
        self.plot_process.finished.connect(lambda code, st: self.finish_external("plot", code))

        # --- Интерфейс ---
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # NAMD
        h1 = QHBoxLayout()
        h1.addWidget(QLabel("Путь к NAMD (namd2/namd3):"))
        self.namd_path = QLineEdit(self.default_namd_path())
        h1.addWidget(self.namd_path)
        b1 = QPushButton("Обзор...")
        b1.clicked.connect(lambda: self.browse_file(self.namd_path, "All files (*)"))
        h1.addWidget(b1)
        layout.addLayout(h1)

        # Конфиг + редактор
        h2 = QHBoxLayout()
        h2.addWidget(QLabel("Конфиг (.conf):"))
        self.conf_path = QLineEdit()
        h2.addWidget(self.conf_path)
        b2 = QPushButton("Обзор...")
        b2.clicked.connect(lambda: self.browse_file(self.conf_path, "NAMD config (*.conf *.namd *.inp);;All files (*)"))
        h2.addWidget(b2)
        b_edit = QPushButton("Редактор...")
        b_edit.clicked.connect(self.open_script_editor)
        h2.addWidget(b_edit)
        layout.addLayout(h2)

        # Топология
        h3 = QHBoxLayout()
        h3.addWidget(QLabel("Топология (.psf/.pdb):"))
        self.top_path = QLineEdit()
        h3.addWidget(self.top_path)
        b3 = QPushButton("Обзор...")
        b3.clicked.connect(lambda: self.browse_file(self.top_path, "Topology (*.psf *.pdb);;All files (*)"))
        h3.addWidget(b3)
        layout.addLayout(h3)

        # DCD
        h4 = QHBoxLayout()
        h4.addWidget(QLabel("Траектория (.dcd):"))
        self.dcd_path = QLineEdit()
        h4.addWidget(self.dcd_path)
        b4 = QPushButton("Обзор...")
        b4.clicked.connect(lambda: self.browse_file(self.dcd_path, "DCD trajectory (*.dcd);;All files (*)"))
        h4.addWidget(b4)
        layout.addLayout(h4)

        # Лог NAMD
        h_log = QHBoxLayout()
        h_log.addWidget(QLabel("Лог NAMD (.log/.out):"))
        self.log_path = QLineEdit()
        h_log.addWidget(self.log_path)
        b_log = QPushButton("Обзор...")
        b_log.clicked.connect(lambda: self.browse_file(self.log_path, "NAMD log (*.log *.out);;All files (*)"))
        h_log.addWidget(b_log)
        layout.addLayout(h_log)

        # Потоки
        h5 = QHBoxLayout()
        h5.addWidget(QLabel("Потоков (+p):"))
        self.threads = QSpinBox()
        self.threads.setRange(1, 128)
        self.threads.setValue(4)
        h5.addWidget(self.threads)
        h5.addStretch()
        layout.addLayout(h5)

        # Кнопки NAMD
        h6 = QHBoxLayout()
        self.btn_run = QPushButton("Запустить NAMD")
        self.btn_run.clicked.connect(self.start_namd)
        self.btn_stop = QPushButton("Остановить NAMD")
        self.btn_stop.clicked.connect(self.stop_namd)
        self.btn_stop.setEnabled(False)
        h6.addWidget(self.btn_run)
        h6.addWidget(self.btn_stop)
        layout.addLayout(h6)

        # Прогресс-бар
        h_progress = QHBoxLayout()
        h_progress.addWidget(QLabel("Прогресс:"))
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        h_progress.addWidget(self.progress_bar)
        layout.addLayout(h_progress)

        # Кнопки анализа
        h7 = QHBoxLayout()
        self.btn_view = QPushButton("Визуализировать (VMD + файлы)")
        self.btn_view.clicked.connect(self.run_view_script)
        self.btn_vmd_plain = QPushButton("Запустить VMD (чистый)")
        self.btn_vmd_plain.clicked.connect(self.run_vmd_plain)
        self.btn_plot = QPushButton("Построить графики")
        self.btn_plot.clicked.connect(self.run_plot_script)
        self.btn_save_log = QPushButton("Сохранить лог...")
        self.btn_save_log.clicked.connect(self.save_log_dialog)
        h7.addWidget(self.btn_view)
        h7.addWidget(self.btn_vmd_plain)
        h7.addWidget(self.btn_plot)
        h7.addWidget(self.btn_save_log)
        layout.addLayout(h7)

        # Лог
        layout.addWidget(QLabel("Лог (диалоговое окно):"))
        self.log_edit = QPlainTextEdit()
        self.log_edit.setReadOnly(True)
        layout.addWidget(self.log_edit)

        self.statusBar().showMessage("Готов")

    def default_namd_path(self):
        candidates = [
            os.path.join(BASE_DIR, "NAMD_3.0.3_Linux-x86_64-multicore", "namd3"),
            os.path.join(BASE_DIR, "namd3"),
            "namd3"
        ]
        for c in candidates:
            if os.path.isfile(c) and os.access(c, os.X_OK):
                return c
        return "namd3"

    def browse_file(self, line_edit, filter_str):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите файл", filter=filter_str)
        if path:
            line_edit.setText(path)

    def open_script_editor(self):
        initial_text = ""
        current_conf = self.conf_path.text().strip()
        if current_conf and os.path.isfile(current_conf):
            try:
                with open(current_conf, "r", errors="replace") as f:
                    initial_text = f.read()
            except Exception as e:
                QMessageBox.warning(self, "Ошибка", f"Не удалось прочитать конфиг: {e}")
        dialog = ScriptEditorDialog(self, initial_text)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            text = dialog.get_text()
            saved_path = dialog.get_saved_path()
            if saved_path:
                try:
                    with open(saved_path, "w", encoding="utf-8") as f:
                        f.write(text)
                    self.conf_path.setText(saved_path)
                    self.write_log(f"Конфиг сохранён как: {saved_path}", "GUI")
                except Exception as e:
                    QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить: {e}")
            elif current_conf and os.path.isfile(current_conf):
                try:
                    with open(current_conf, "w", encoding="utf-8") as f:
                        f.write(text)
                    self.write_log(f"Конфиг обновлён: {current_conf}", "GUI")
                except Exception as e:
                    QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить: {e}")
            else:
                QMessageBox.information(self, "Информация",
                                        "Конфиг не сохранён (не указан путь). Используйте «Сохранить как...».")

    def write_log(self, text, tag="GUI"):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] [{tag}] {text}"
        self.log_edit.moveCursor(self.log_edit.textCursor().MoveOperation.End)
        self.log_edit.insertPlainText(line)

    def get_log_text(self):
        return self.log_edit.toPlainText()

    def log_stdout(self, process, tag):
        data = process.readAllStandardOutput().data().decode('utf-8', errors='replace')
        self.write_log(data, tag)
        if tag == "NAMD":
            self.parse_progress(data)

    def log_stderr(self, process, tag):
        data = process.readAllStandardError().data().decode('utf-8', errors='replace')
        self.write_log(data, tag)

    def parse_progress(self, text):
        if self.total_steps is None:
            return
        matches = re.findall(r"(?:Step|TIMING:)\s+(\d+)", text)
        if matches:
            self.current_step = int(matches[-1])
            percent = min(100, int(self.current_step * 100 / self.total_steps))
            self.progress_bar.setValue(percent)
            self.statusBar().showMessage(f"NAMD: шаг {self.current_step} / {self.total_steps} ({percent}%)")

    def parse_total_steps(self, conf_path):
        try:
            with open(conf_path, 'r', errors='replace') as f:
                content = f.read()
            match = re.search(r"^\s*(?:run|numsteps)\s+(\d+)", content, re.MULTILINE | re.IGNORECASE)
            if match:
                return int(match.group(1))
        except Exception:
            pass
        return None

    def start_namd(self):
        namd = self.namd_path.text().strip()
        conf = self.conf_path.text().strip()
        if not namd or not conf:
            QMessageBox.warning(self, "Ошибка", "Укажите NAMD и конфиг.")
            return
        if not os.path.isfile(conf):
            QMessageBox.warning(self, "Ошибка", "Конфигурационный файл не найден.")
            return
        if os.sep in namd:
            if not os.path.isfile(namd):
                QMessageBox.warning(self, "Ошибка", f"Файл NAMD не найден: {namd}")
                return
            if not os.access(namd, os.X_OK):
                QMessageBox.warning(self, "Ошибка", f"Файл NAMD не является исполняемым: {namd}")
                return

        self.total_steps = self.parse_total_steps(conf)
        self.current_step = 0
        if self.total_steps:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
        else:
            self.progress_bar.setRange(0, 0)

        args = [f"+p{self.threads.value()}", conf]
        self.write_log(f"Запуск NAMD: {namd} {' '.join(args)}", "GUI")
        if self.total_steps:
            self.write_log(f"Общее число шагов: {self.total_steps}", "GUI")
        else:
            self.write_log("Общее число шагов не найдено (неопределённый прогресс)", "GUI")

        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.statusBar().showMessage("NAMD запущен...")
        self.namd_process.start(namd, args)

    def stop_namd(self):
        if self.namd_process.state() == QProcess.ProcessState.Running:
            self.namd_process.terminate()
            self.write_log("NAMD остановлен пользователем", "GUI")
            self.statusBar().showMessage("Остановлено")
            if not self.namd_process.waitForFinished(3000):
                self.namd_process.kill()

    def namd_finished(self, code, status):
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)
        if self.total_steps:
            self.progress_bar.setValue(100)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
        self.write_log(f"NAMD завершён, код: {code}", "GUI")
        self.statusBar().showMessage(f"NAMD завершён (код {code})")

    def finish_external(self, tag, code):
        self.write_log(f"[{tag}] завершён, код: {code}", "GUI")
        self.statusBar().showMessage(f"{tag}: завершён (код {code})")

    def save_log_dialog(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить лог", "namd_gui.log", "Log files (*.log *.txt);;All files (*)"
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(self.get_log_text())
                self.statusBar().showMessage(f"Лог сохранён: {path}")
            except Exception as e:
                QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить лог: {e}")

    def run_view_script(self):
        top = self.top_path.text().strip()
        dcd = self.dcd_path.text().strip()
        if not top or not dcd or not os.path.isfile(top) or not os.path.isfile(dcd):
            QMessageBox.warning(self, "Ошибка", "Укажите топологию и DCD.")
            return

        tcl_content = f"""
        mol new {{{top}}} type pdb
        mol addfile {{{dcd}}} type dcd waitfor all
        animate forward
        """
        tcl_file = tempfile.NamedTemporaryFile(delete=False, suffix=".tcl", mode="w", encoding="utf-8")
        tcl_file.write(tcl_content)
        tcl_file.close()
        self.write_log(f"VMD Tcl-скрипт: {tcl_file.name}", "GUI")

        vmd_launcher = os.path.join(BASE_DIR, "run_vmd.sh")
        if not os.path.isfile(vmd_launcher):
            QMessageBox.warning(self, "Ошибка", f"Не найден скрипт запуска VMD: {vmd_launcher}")
            return
        self.write_log(f"Запуск VMD через {vmd_launcher}...", "GUI")
        self.statusBar().showMessage("Запуск VMD...")
        self.view_process.start(vmd_launcher, ["-e", tcl_file.name])

    def run_vmd_plain(self):
        vmd_launcher = os.path.join(BASE_DIR, "run_vmd.sh")
        if not os.path.isfile(vmd_launcher):
            QMessageBox.warning(self, "Ошибка", f"Не найден скрипт запуска VMD: {vmd_launcher}")
            return
        self.write_log(f"Запуск VMD (чистый) через {vmd_launcher}...", "GUI")
        self.statusBar().showMessage("Запуск VMD (чистый)...")
        self.view_process.start(vmd_launcher, [])

    def run_plot_script(self):
        top = self.top_path.text().strip()
        dcd = self.dcd_path.text().strip()
        log = self.log_path.text().strip()
        if not top or not dcd or not os.path.isfile(top) or not os.path.isfile(dcd):
            QMessageBox.warning(self, "Ошибка", "Укажите топологию и DCD.")
            return
        # Ищем скрипт анализа в папке с бинарником
        script = os.path.join(BASE_DIR, "plot_dcd4.py")
        if not os.path.isfile(script):
            script = os.path.join(BASE_DIR, "distance_atoms.py")
        if not os.path.isfile(script):
            QMessageBox.warning(self, "Ошибка", "Не найден скрипт для построения графиков (plot_dcd4.py или distance_atoms.py).")
            return
        args = [script, top, dcd]
        if log and os.path.isfile(log):
            args.append(log)
        else:
            log_text = self.get_log_text()
            if log_text.strip():
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".log", mode="w", encoding="utf-8")
                tmp.write(log_text)
                tmp.close()
                args.append(tmp.name)
                self.write_log(f"Лог передан плоттеру через временный файл: {tmp.name}", "GUI")
        self.write_log(f"Запуск {os.path.basename(script)}", "GUI")
        self.statusBar().showMessage("Построение графиков...")
        self.plot_process.start("python3", args)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = NamdRunner()
    win.show()
    sys.exit(app.exec())
