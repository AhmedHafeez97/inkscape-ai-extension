#!/usr/bin/env python3
import subprocess
from pathlib import Path
import inkex


class SvgAIGenerate(inkex.EffectExtension):
    def add_arguments(self, pars):
        pars.add_argument("--engine_dir", default="")
        pars.add_argument("--prompt", default="")

    def effect(self):
        engine_dir_raw = (self.options.engine_dir or "").strip()
        prompt = (self.options.prompt or "").strip()

        if not engine_dir_raw:
            raise inkex.AbortExtension("Please select the Engine folder.")
        if not prompt:
            raise inkex.AbortExtension("Please enter a prompt.")

        engine_dir = Path(engine_dir_raw).expanduser()
        engine_py = engine_dir / "generate_svg.py"
        venv_py = engine_dir / ".venv" / "bin" / "python3"

        if not venv_py.exists():
            raise inkex.AbortExtension(f"Could not find venv python:\n{venv_py}")
        if not engine_py.exists():
            raise inkex.AbortExtension(f"Could not find generate_svg.py in:\n{engine_dir}")
        if not (engine_dir / "config.json").exists():
            raise inkex.AbortExtension(f"Could not find config.json in:\n{engine_dir}")

        # Call your AI engine
        try:
            result = subprocess.run(
                [str(venv_py), str(engine_py), prompt],
                cwd=str(engine_dir),
                check=True,
                capture_output=True,
                text=True,
            )
        except subprocess.CalledProcessError as e:
            err = (e.stderr or "").strip()
            raise inkex.AbortExtension("AI engine error:\n" + (err[:1500] or "Unknown error"))

        svg = (result.stdout or "").strip()
        if not svg.startswith("<svg"):
            raise inkex.AbortExtension("Engine did not return SVG.")

        # ---- Insert into a named group ----
        root = self.document.getroot()

        group = inkex.Group()
        group.label = self._next_group_label(root, base="AI_Generated")
        root.add(group)

        frag_root = inkex.elements.load_svg(svg).getroot()

        # Move generated elements into our group
        for child in list(frag_root):
            frag_root.remove(child)
            group.add(child)

        # ---- Center (and optionally scale down) on the page ----
        bbox = group.bounding_box()
        if bbox is None:
            return

        # Page size from document root width/height (works across inkex versions)
        # If width/height missing, fallback to viewBox if available.
        page_w = self._doc_page_width()
        page_h = self._doc_page_height()

        # Centers
        gx = (bbox.left + bbox.right) / 2.0
        gy = (bbox.top + bbox.bottom) / 2.0
        px = page_w / 2.0
        py = page_h / 2.0

        # Optional: scale down to fit 70% of page, never upscale
        target_frac = 0.70
        g_w = max(1e-9, (bbox.right - bbox.left))
        g_h = max(1e-9, (bbox.bottom - bbox.top))

        scale = min((page_w * target_frac) / g_w, (page_h * target_frac) / g_h, 1.0)
        if scale < 1.0:
            group.transform = (
                group.transform
                @ inkex.Transform(f"translate({gx},{gy}) scale({scale}) translate({-gx},{-gy})")
            )
            bbox = group.bounding_box()
            if bbox is None:
                return
            gx = (bbox.left + bbox.right) / 2.0
            gy = (bbox.top + bbox.bottom) / 2.0

        # Translate to page center
        dx = px - gx
        dy = py - gy
        group.transform = group.transform @ inkex.Transform(f"translate({dx},{dy})")

    def _doc_page_width(self) -> float:
        w = self.svg.get("width")
        if w:
            return float(self.svg.unittouu(w))
        # fallback to viewBox width
        vb = self.svg.get_viewbox()
        if vb:
            return float(vb.width)
        return 1052.36  # arbitrary fallback (A4-ish px), should rarely hit

    def _doc_page_height(self) -> float:
        h = self.svg.get("height")
        if h:
            return float(self.svg.unittouu(h))
        vb = self.svg.get_viewbox()
        if vb:
            return float(vb.height)
        return 744.09  # arbitrary fallback

    def _next_group_label(self, root, base="AI_Generated"):
        existing = set()
        for el in root.iter():
            if hasattr(el, "label") and el.label:
                existing.add(el.label)

        if base not in existing:
            return base

        i = 2
        while f"{base}_{i}" in existing:
            i += 1
        return f"{base}_{i}"


if __name__ == "__main__":
    SvgAIGenerate().run()
