"""Desktop interface for the lossless NCA to NSP repacker."""
import queue
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from repacker import pack, plan, directory_files, warnings, Cancelled

TITLE = "NCA to NSP Repacker"
NOTICE = "I have the legal right to package these files. I will not use them for piracy."


class App:
    def __init__(self, root):
        self.root = root
        self.paths = []
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        root.title(TITLE)
        self.icon = tk.PhotoImage(file=str(Path(__file__).resolve().parent / "assets" / "icon.png"))
        root.iconphoto(True, self.icon)
        root.geometry("760x590")
        root.minsize(660, 540)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        frame = ttk.Frame(root, padding=22)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        ttk.Label(frame, text=TITLE, font=("Segoe UI", 22, "bold")).grid(
            row=0, column=0, sticky="w")
        ttk.Label(frame, text="Package existing content archives. No decryption or game downloads.").grid(
            row=1, column=0, sticky="w", pady=(3, 16))
        toolbar = ttk.Frame(frame)
        toolbar.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        self.controls = []
        for label, action in (("Add files", self.add_files),
                              ("Add folder", self.add_folder),
                              ("Remove selected", self.remove),
                              ("Clear", self.clear)):
            button = ttk.Button(toolbar, text=label, command=action)
            button.pack(side="left", padx=(0, 8))
            self.controls.append(button)
        listing = ttk.Frame(frame)
        listing.grid(row=3, column=0, sticky="nsew")
        self.tree = ttk.Treeview(listing, columns=("size",), show="tree headings",
                                 selectmode="extended")
        self.tree.heading("#0", text="Archive")
        self.tree.heading("size", text="Size")
        self.tree.column("#0", width=440)
        self.tree.column("size", width=125, anchor="e", stretch=False)
        scroll = ttk.Scrollbar(listing, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.summary = tk.StringVar(value="No files selected")
        ttk.Label(frame, textvariable=self.summary).grid(row=4, column=0, sticky="w", pady=(8, 12))
        ttk.Label(frame, text="Output NSP").grid(row=5, column=0, sticky="w")
        destination = ttk.Frame(frame)
        destination.grid(row=6, column=0, sticky="ew", pady=(4, 10))
        self.output = tk.StringVar()
        entry = ttk.Entry(destination, textvariable=self.output)
        entry.pack(side="left", fill="x", expand=True)
        browse = ttk.Button(destination, text="Browse...", command=self.choose_output)
        browse.pack(side="right", padx=(8, 0))
        self.controls.extend([entry, browse])
        self.consent = tk.BooleanVar(value=False)
        consent = ttk.Checkbutton(frame, text=NOTICE, variable=self.consent,
                                  command=self.update_buttons)
        consent.grid(row=7, column=0, sticky="w", pady=(2, 8))
        self.controls.append(consent)
        self.progress = ttk.Progressbar(frame, maximum=100, mode="determinate")
        self.progress.grid(row=8, column=0, sticky="ew", pady=(6, 4))
        self.status = tk.StringVar(value="Select files to begin.")
        ttk.Label(frame, textvariable=self.status, wraplength=665).grid(
            row=9, column=0, sticky="w", pady=(2, 8))
        actions = ttk.Frame(frame)
        actions.grid(row=10, column=0, sticky="ew")
        self.start_button = ttk.Button(actions, text="Create verified NSP", command=self.start)
        self.start_button.pack(side="right")
        self.cancel_button = ttk.Button(actions, text="Cancel", command=self.cancel)
        self.cancel_button.pack(side="right", padx=(0, 8))
        ttk.Button(actions, text="About", command=self.about).pack(side="left")
        self.output.trace_add("write", lambda *_: self.update_buttons())
        self.update_buttons()
        root.after(100, self.poll)

    def add(self, paths):
        existing = {str(p).casefold() for p in self.paths}
        for p in map(Path, paths):
            key = str(p).casefold()
            if key not in existing:
                self.paths.append(p)
                existing.add(key)
        if self.paths and not self.output.get():
            folder = self.paths[0].parent
            self.output.set(str(folder / (folder.name + ".nsp")))
        self.refresh()

    def add_files(self):
        self.add(filedialog.askopenfilenames(title="Select existing archives",
                  filetypes=[("Content archives", "*.nca *.tik *.cert"), ("All files", "*.*")]))

    def add_folder(self):
        folder = filedialog.askdirectory(title="Select a folder containing archives")
        if folder:
            try:
                paths = directory_files(folder)
                if not paths:
                    messagebox.showinfo(TITLE, "No archive files found directly in that folder.")
                self.add(paths)
            except OSError as exc:
                messagebox.showerror(TITLE, str(exc))

    def remove(self):
        indices = {int(i) for i in self.tree.selection()}
        self.paths = [p for i, p in enumerate(self.paths) if i not in indices]
        self.refresh()

    def clear(self):
        self.paths.clear()
        self.output.set("")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        total = 0
        for i, p in enumerate(self.paths):
            try:
                size = p.stat().st_size
                total += size
                label = f"{size / 1024**2:,.2f} MiB"
            except OSError:
                label = "Unavailable"
            self.tree.insert("", "end", iid=str(i), text=p.name, values=(label,))
        self.summary.set(f"{len(self.paths)} archives  |  {total / 1024**3:,.3f} GiB")
        self.update_buttons()

    def choose_output(self):
        path = filedialog.asksaveasfilename(title="Save NSP", defaultextension=".nsp",
                                            filetypes=[("NSP package", "*.nsp")])
        if path:
            self.output.set(path)

    def update_buttons(self):
        ready = not self.busy and self.paths and self.output.get().strip() and self.consent.get()
        self.start_button.configure(state="normal" if ready else "disabled")
        self.cancel_button.configure(state="normal" if self.busy else "disabled")
        for widget in self.controls:
            widget.configure(state="disabled" if self.busy else "normal")

    def start(self):
        if self.busy or not self.consent.get():
            return
        try:
            _, records, _ = plan(self.paths)
        except (ValueError, OSError) as exc:
            messagebox.showerror(TITLE, str(exc))
            return
        warning = warnings(records)
        if warning and not messagebox.askyesno(TITLE, warning + "\n\nContinue packaging anyway?"):
            return
        paths = tuple(self.paths)
        output = self.output.get().strip()
        self.stop.clear()
        self.busy = True
        self.progress["value"] = 0
        self.status.set("Preparing package...")
        self.update_buttons()

        def worker():
            try:
                result = pack(paths, output,
                              lambda *args: self.events.put(("progress", args)),
                              self.stop.is_set)
                self.events.put(("success", str(result)))
            except Cancelled as exc:
                self.events.put(("cancelled", str(exc)))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=False).start()

    def poll(self):
        try:
            while True:
                event, data = self.events.get_nowait()
                if event == "progress":
                    phase, name, done, total = data
                    self.progress["value"] = 100 * done / total
                    self.status.set(f"{phase}: {name} ({100 * done / total:.1f}%)")
                else:
                    self.busy = False
                    self.update_buttons()
                    if event == "success":
                        self.progress["value"] = 100
                        self.status.set("Package and payload hashes verified.")
                        messagebox.showinfo(TITLE, "Created and verified:\n" + data
                                            + "\n\nGame completeness and playability are not verified.")
                    else:
                        self.status.set(data)
                        if event == "error":
                            messagebox.showerror(TITLE, data)
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def cancel(self):
        self.stop.set()
        self.status.set("Cancellation requested...")

    def close(self):
        if self.busy:
            if messagebox.askyesno(TITLE, "Cancel the current operation?"):
                self.cancel()
            return
        self.root.destroy()

    def about(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("About and licenses")
        dialog.geometry("760x550")
        dialog.transient(self.root)
        frame = ttk.Frame(dialog, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=TITLE + " 0.1.2", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        content = tk.Text(frame, wrap="word", font=("Segoe UI", 10))
        scroll = ttk.Scrollbar(frame, command=content.yview)
        content.configure(yscrollcommand=scroll.set)
        ttk.Button(frame, text="Close", command=dialog.destroy).pack(side="bottom", anchor="e", pady=(8, 0))
        scroll.pack(side="right", fill="y")
        content.pack(side="left", fill="both", expand=True)
        base = Path(__file__).resolve().parent
        for name in ("LEGAL.md", "LICENSE", "THIRD_PARTY_NOTICES.txt"):
            path = base / name
            if path.is_file():
                content.insert("end", path.read_text(encoding="utf-8") + "\n\n")
        content.configure(state="disabled")


def self_test():
    """Check the bundled GUI and pack synthetic files without user data."""
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        a = base / "test.nca"
        a.write_bytes(b"synthetic content" * 1024)
        out = base / "test.nsp"
        pack([a], out)
        data = out.read_bytes()
        if not data.startswith(b"PFS0") or not data.endswith(a.read_bytes()):
            raise RuntimeError("Packaging self-test failed.")
        root = tk.Tk()
        root.withdraw()
        app = App(root)
        app.add([a])
        app.consent.set(True)
        app.update_buttons()
        if str(app.start_button.cget("state")) != "normal":
            raise RuntimeError("GUI self-test failed.")
        app.about()
        root.update_idletasks()
        if getattr(sys, "frozen", False):
            for name in ("LEGAL.md", "LICENSE", "THIRD_PARTY_NOTICES.txt"):
                if not (Path(__file__).resolve().parent / name).is_file():
                    raise RuntimeError("Missing bundled notice: " + name)
        root.destroy()


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        root = tk.Tk()
        App(root)
        root.mainloop()
