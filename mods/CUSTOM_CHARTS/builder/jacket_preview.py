"""Live jacket thumbnail: shows the picture the way the compiled chart will have it."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk


class JacketPreview(ttk.Frame):
    """Follows `var` (an image path). With `fallback`, an empty path shows that one."""

    def __init__(self, parent, var: tk.StringVar, size: int, fallback: tk.StringVar | None = None):
        super().__init__(parent)
        self.var, self.fallback, self.size = var, fallback, size
        self._photo = None  # Tk drops the image if nothing holds a reference
        box = ttk.Frame(self, width=size, height=size, relief="solid", borderwidth=1)
        box.pack_propagate(False)
        box.pack()
        self.picture = ttk.Label(box, anchor="center", justify="center", wraplength=size - 8)
        self.picture.pack(fill="both", expand=True)
        self.caption = ttk.Label(self, foreground="#888", justify="center", wraplength=max(size, 150))
        self.caption.pack()
        self._traces = [
            (v, v.trace_add("write", lambda *_: self.refresh()))
            for v in (var, fallback)
            if v is not None
        ]
        self.bind("<Destroy>", self._untrace)
        self.refresh()

    def _untrace(self, event):
        if event.widget is not self:
            return
        for var, name in self._traces:
            var.trace_remove("write", name)
        self._traces = []

    def _show(self, text: str, caption: str = "", photo=None):
        self._photo = photo
        self.picture.configure(image=photo or "", text=text)
        self.caption.configure(text=caption)

    def refresh(self):
        path, inherited = self.var.get().strip(), False
        if not path and self.fallback is not None:
            path, inherited = self.fallback.get().strip(), True
        if not path or not os.path.isfile(path):
            self._show("File not found" if path else "No jacket")
            return
        try:
            from PIL import Image, ImageTk

            with Image.open(path) as im:
                w, h = im.size
                # same convert + square resize as encode._compile_jacket
                thumb = im.convert("RGBA").resize((self.size, self.size), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(thumb, master=self)
        except Exception as e:
            self._show(f"Cannot show image: {e}")
            return
        notes = [f"{w}×{h}"]
        if inherited:
            notes.append("main jacket")
        if w != h:
            notes.append("not square: will be stretched")
        self._show("", ", ".join(notes), photo)
