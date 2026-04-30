"""Tkinter GUI for GhostTrack."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from ghosttrack.core import DEFAULT_REGION, lookup_ip, lookup_own_ip, lookup_phone, username_probe


def _run_async(app: tk.Tk, fn, on_done):
    """Run fn() in a thread; on_done(result) on Tk mainloop."""

    def worker():
        try:
            result = fn()
            try:
                app.after(0, lambda: on_done(result))
            except tk.TclError:
                pass
        except Exception as e:
            try:
                app.after(0, lambda err=e: on_done({"ok": False, "error": str(err)}))
            except tk.TclError:
                pass

    threading.Thread(target=worker, daemon=True).start()


def build_app() -> tk.Tk:
    root = tk.Tk()
    root.title("GhostTrack - OSINT lookup")
    root.minsize(640, 520)
    root.geometry("780x580")

    style = ttk.Style()
    if root.tk.call("tk", "windowingsystem") == "win32":
        style.theme_use("vista")

    frm = ttk.Frame(root, padding=12)
    frm.pack(fill=tk.BOTH, expand=True)

    nb = ttk.Notebook(frm)
    nb.pack(fill=tk.BOTH, expand=True)

    busy_q: queue.Queue[tuple[bool, str]] = queue.Queue()

    def poll_busy():
        try:
            while True:
                flag, msg = busy_q.get_nowait()
                if flag:
                    status_var.set(msg)
                    prog.start(10)
                else:
                    prog.stop()
                    status_var.set(msg or "Ready")
        except queue.Empty:
            pass
        root.after(120, poll_busy)

    status_var = tk.StringVar(value="Ready")
    prog = ttk.Progressbar(frm, mode="indeterminate", length=160)
    prog.pack(fill=tk.X, pady=(8, 0))
    ttk.Label(frm, textvariable=status_var).pack(anchor=tk.W, pady=(4, 0))

    poll_busy()

    mono = ("Consolas", 10)
    if root.tk.call("tk", "windowingsystem") == "x11":
        mono = ("DejaVu Sans Mono", 10)

    tab_ip = ttk.Frame(nb, padding=8)
    nb.add(tab_ip, text="IP lookup")
    ip_row = ttk.Frame(tab_ip)
    ip_row.pack(fill=tk.X)
    ttk.Label(ip_row, text="Target IP:").pack(side=tk.LEFT)
    ip_entry = ttk.Entry(ip_row, width=36)
    ip_entry.pack(side=tk.LEFT, padx=(6, 12))
    ip_btn = ttk.Button(ip_row, text="Lookup")

    ip_out = scrolledtext.ScrolledText(tab_ip, height=22, wrap=tk.WORD, font=mono)
    ip_out.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
    ip_out.tag_configure("label", font=("Segoe UI Semibold", 10))

    def do_ip():
        target = ip_entry.get()

        def task():
            busy_q.put((True, "Querying IP…"))
            out = lookup_ip(target)
            busy_q.put((False, "Ready"))
            return out

        def done(res):
            if not res.get("ok"):
                messagebox.showerror("Lookup failed", res.get("error", "Unknown error"))
                return
            ip_out.configure(state="normal")
            ip_out.delete("1.0", tk.END)
            for key, val in res["lines"]:
                ip_out.insert(tk.END, f"{key}: ", ("label",))
                ip_out.insert(tk.END, f"{val}\n")
            ip_out.configure(state="disabled")

        _run_async(root, task, done)

    ip_btn.configure(command=do_ip)
    ip_entry.bind("<Return>", lambda _e: do_ip())

    tab_me = ttk.Frame(nb, padding=8)
    nb.add(tab_me, text="Your public IP")
    me_btn = ttk.Button(tab_me, text="Refresh")
    me_btn.pack(anchor=tk.W)
    me_label = ttk.Label(tab_me, text="—", font=("Segoe UI", 14))
    me_label.pack(anchor=tk.W, pady=16)

    def do_me():

        def task():
            busy_q.put((True, "Fetching public IP…"))
            out = lookup_own_ip()
            busy_q.put((False, "Ready"))
            return out

        def done(res):
            if not res.get("ok"):
                messagebox.showerror("Failed", res.get("error", "Unknown error"))
                me_label.configure(text="—")
                return
            me_label.configure(text=res["ip"])

        _run_async(root, task, done)

    me_btn.configure(command=do_me)

    tab_phone = ttk.Frame(nb, padding=8)
    nb.add(tab_phone, text="Phone number")
    ph_row = ttk.Frame(tab_phone)
    ph_row.pack(fill=tk.X)
    ttk.Label(ph_row, text="Number (use +country):").pack(side=tk.LEFT)
    ph_entry = ttk.Entry(ph_row, width=28)
    ph_entry.pack(side=tk.LEFT, padx=(6, 16))
    ttk.Label(ph_row, text="Default region ISO:").pack(side=tk.LEFT)
    region_entry = ttk.Entry(ph_row, width=6)
    region_entry.insert(0, DEFAULT_REGION)
    region_entry.pack(side=tk.LEFT, padx=(6, 12))
    ph_btn = ttk.Button(ph_row, text="Parse")

    ph_out = scrolledtext.ScrolledText(tab_phone, height=20, wrap=tk.WORD, font=mono)
    ph_out.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
    ph_out.tag_configure("label", font=("Segoe UI Semibold", 10))

    def do_phone():
        raw = ph_entry.get()
        region = region_entry.get().strip() or DEFAULT_REGION

        def task():
            busy_q.put((True, "Parsing number…"))
            out = lookup_phone(raw, region)
            busy_q.put((False, "Ready"))
            return out

        def done(res):
            if not res.get("ok"):
                messagebox.showerror("Parse failed", res.get("error", "Unknown error"))
                return
            ph_out.configure(state="normal")
            ph_out.delete("1.0", tk.END)
            for key, val in res["lines"]:
                ph_out.insert(tk.END, f"{key}: ", ("label",))
                ph_out.insert(tk.END, f"{val}\n")
            ph_out.configure(state="disabled")

        _run_async(root, task, done)

    ph_btn.configure(command=do_phone)
    ph_entry.bind("<Return>", lambda _e: do_phone())

    tab_user = ttk.Frame(nb, padding=8)
    nb.add(tab_user, text="Username probe")
    u_row = ttk.Frame(tab_user)
    u_row.pack(fill=tk.X)
    ttk.Label(u_row, text="Username:").pack(side=tk.LEFT)
    u_entry = ttk.Entry(u_row, width=32)
    u_entry.pack(side=tk.LEFT, padx=(6, 12))
    u_btn = ttk.Button(u_row, text="Probe")

    cols = ("platform", "status", "detail")
    tree_frm = ttk.Frame(tab_user)
    tree_frm.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
    scroll_y = ttk.Scrollbar(tree_frm)
    scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
    tree = ttk.Treeview(tree_frm, columns=cols, show="headings", yscrollcommand=scroll_y.set, height=18)
    scroll_y.configure(command=tree.yview)
    tree.heading("platform", text="Platform")
    tree.heading("status", text="Status")
    tree.heading("detail", text="Link / detail")
    tree.column("platform", width=110)
    tree.column("status", width=100)
    tree.column("detail", width=420)
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    note_var = tk.StringVar(value="")
    ttk.Label(tab_user, textvariable=note_var, wraplength=700).pack(anchor=tk.W, pady=(8, 0))

    def do_user():
        name = u_entry.get()

        def task():
            busy_q.put((True, "Probing sites…"))
            out = username_probe(name)
            busy_q.put((False, "Ready"))
            return out

        def done(res):
            for i in tree.get_children():
                tree.delete(i)
            if not res.get("ok"):
                messagebox.showerror("Failed", res.get("error", "Unknown error"))
                note_var.set("")
                return
            for plat, st, detail in res["rows"]:
                tree.insert("", tk.END, values=(plat, st, detail))
            note_var.set(res.get("note", ""))

        _run_async(root, task, done)

    u_btn.configure(command=do_user)
    u_entry.bind("<Return>", lambda _e: do_user())

    foot = ttk.Label(
        frm,
        text="For authorized security research and self-checks only.",
        foreground="#555",
        wraplength=720,
    )
    foot.pack(anchor=tk.W, pady=(10, 0))

    return root


def main() -> None:
    app = build_app()
    app.mainloop()


if __name__ == "__main__":
    main()
