import base64
import os
import struct
import zlib
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
from crewai import Task
from crewai.tools import BaseTool
from openai import OpenAI
from PIL import Image
from pydantic import BaseModel, Field
from rembg import remove

GRID_COLS = 2
GRID_ROWS = 3
SHEET_WIDTH = 1024
SHEET_HEIGHT = 1536
SPLIT_TOLERANCE = 0.12
MIN_CONTENT_FRACTION = 0.04

FRAME_GRID = [
    (0, 0, "walk_a",     "standing upright, alert stance, arms raised and ready — entire body visible, fingertips to feet, nothing cropped"),
    (1, 0, "walk_b",     "mid-stride body bob, torso slightly lowered and leaning forward, arms out for balance — entire body visible, fingertips to feet, nothing cropped"),
    (0, 1, "pain",       "recoiling, torso wrenched backward, arms thrown wide, head snapped back — entire body visible, fingertips to feet, nothing cropped"),
    (1, 1, "death1",     "stumbling forward, knees buckling, upper body pitching forward, off balance — entire body visible, fingertips to feet, nothing cropped"),
    (0, 2, "death2",     "lying completely flat and still on the ground, sprawled, seen from a slight top-down angle — entire body visible, nothing cropped"),
    (1, 2, "projectile", "{projectile_art_prompt} — small object only, centered, no creature, nothing else"),
]


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def build_sheet_prompt(art_prompt: str, projectile_art_prompt: str, feedback: str = "") -> str:
    panels = "\n".join(
        f"  Panel {col + 1 + row * GRID_COLS} "
        f"(row {row + 1} of {GRID_ROWS}, column {col + 1} of {GRID_COLS}): "
        f"{desc.format(projectile_art_prompt=projectile_art_prompt)}"
        for col, row, _, desc in FRAME_GRID
    )
    retry_note = f"\n\nIMPORTANT CORRECTION FROM PREVIOUS ATTEMPT: {feedback}" if feedback else ""
    return (
        f"Draw a portrait-orientation image ({SHEET_WIDTH}x{SHEET_HEIGHT}) divided into exactly "
        f"{GRID_COLS * GRID_ROWS} equal square panels arranged in {GRID_ROWS} rows and {GRID_COLS} columns. "
        f"Separate panels with thin dark lines. "
        f"No rulers. No tick marks. No measurements. No labels. No text. "
        f"Exactly {GRID_COLS} columns and exactly {GRID_ROWS} rows — no more, no less.\n\n"
        f"Every creature panel shows the same character: {art_prompt}\n\n"
        f"All creature panels face directly toward the viewer — no side views, no three-quarter views.\n\n"
        f"CRITICAL SIZING RULE: Each character must be drawn small — occupying no more than 70% of "
        f"the panel's height and 70% of the panel's width — centered in the panel with at least 15% "
        f"empty margin on every side (top, bottom, left, right). The feet must be clearly visible above "
        f"the bottom border. The head must be clearly visible below the top border. No body part may "
        f"touch or cross the panel border. If in doubt, draw the character smaller.\n\n"
        f"Panel contents:\n{panels}\n\n"
        f"Art style: digitized painted illustration in the style of classic 1993 fantasy video game sprites — "
        f"muted earthy colors, high contrast shading, volumetric painted texture, imposing and dynamic. "
        f"No cartoon style, no pixel art, no anime."
        f"{retry_note}"
    )


# ---------------------------------------------------------------------------
# Tool
# ---------------------------------------------------------------------------

class GenerateSpriteSheetInput(BaseModel):
    art_prompt: str = Field(..., description="DALL-E prompt describing the creature's visual appearance")
    projectile_art_prompt: str = Field(..., description="DALL-E prompt describing only the projectile object")
    monster_slug: str = Field(..., description="Snake_case folder name for the monster, e.g. 'cowboy_sloth'")
    feedback: str = Field("", description="Validation feedback from a previous failed attempt, if any")


class GenerateSpriteSheetTool(BaseTool):
    name: str = "Generate Sprite Sheet"
    description: str = (
        "Generates a sprite sheet image containing all animation frames for a Doom monster "
        "arranged in a 2-column by 3-row grid. Saves the sheet to monsters/<slug>/sprites_raw/sheet.png "
        "and returns the absolute file path."
    )
    args_schema: type[BaseModel] = GenerateSpriteSheetInput

    def _run(self, art_prompt: str, projectile_art_prompt: str, monster_slug: str, feedback: str = "") -> str:
        # Sanitize prompts to avoid DALL-E content policy rejections
        def sanitize(text: str) -> str:
            replacements = [
                ("demon", "creature"), ("Demon", "Creature"),
                ("devil", "creature"), ("Devil", "Creature"),
                ("undead", "spectral"), ("Undead", "Spectral"),
                ("gore", "dramatic"), ("blood", "energy"),
                ("acid", "glowing liquid"), ("spit", "projectile"),
                ("kill", "defeat"), ("death", "defeat"), ("Death", "Defeat"),
                ("snarling", "expressive"), ("bared teeth", "open mouth"),
                ("sharp teeth", "pointed features"), ("fangs", "pointed teeth"),
                ("claws", "talons"), ("fierce", "imposing"),
                ("menacing", "imposing"), ("aggressive", "dynamic"),
                ("dark gritty", "stylized"), ("gritty", "detailed"),
            ]
            for old, new in replacements:
                text = text.replace(old, new)
            return text
        prompt = build_sheet_prompt(sanitize(art_prompt), sanitize(projectile_art_prompt), feedback)

        client = OpenAI()
        model = os.environ.get("IMAGE_MODEL", "gpt-image-1")  # override via IMAGE_MODEL env var
        params = dict(model=model, prompt=prompt, size=f"{SHEET_WIDTH}x{SHEET_HEIGHT}", n=1)
        if model == "gpt-image-1":
            params["quality"] = "medium"
        else:
            params["response_format"] = "b64_json"
        response = client.images.generate(**params)
        sheet_bytes = base64.b64decode(response.data[0].b64_json)

        output_dir = Path("monsters") / monster_slug / "sprites_raw"
        output_dir.mkdir(parents=True, exist_ok=True)
        sheet_path = output_dir / "sheet.png"
        sheet_path.write_bytes(sheet_bytes)

        return str(sheet_path.resolve())


# ---------------------------------------------------------------------------
# Grid detection helpers
# ---------------------------------------------------------------------------

def _find_grid_cuts(sheet: Image.Image, border: int = 4):
    gray = np.array(sheet.convert("L"), dtype=float)
    h, w = gray.shape

    def find_split(means, total, parts, idx):
        expected = total * idx // parts
        margin = total // (parts * 5)
        lo = max(0, expected - margin)
        hi = min(total, expected + margin)
        return lo + int(np.argmin(means[lo:hi]))

    x_splits = [find_split(gray.mean(axis=0), w, GRID_COLS, i) for i in range(1, GRID_COLS)]
    y_splits = [find_split(gray.mean(axis=1), h, GRID_ROWS, i) for i in range(1, GRID_ROWS)]

    x_cuts = [0] + x_splits + [w]
    y_cuts = [0] + y_splits + [h]

    x_inset = [(x_cuts[i] + border, x_cuts[i + 1] - border) for i in range(GRID_COLS)]
    y_inset = [(y_cuts[i] + border, y_cuts[i + 1] - border) for i in range(GRID_ROWS)]

    return x_inset, y_inset, x_splits, y_splits, gray


# ---------------------------------------------------------------------------
# Guardrail
# ---------------------------------------------------------------------------

def validate_sprite_sheet(result: "Task") -> tuple[bool, Any]:
    """
    CrewAI guardrail: validates that the generated sheet has a detectable
    3x2 grid with content in every cell.
    Returns (True, path) on success or (False, feedback) to trigger a retry.
    """
    sheet_path = result.raw.strip().splitlines()[-1].strip()

    # If the agent returned an error message instead of a path, fail fast with clear guidance
    if not sheet_path.startswith("/") or not sheet_path.endswith(".png"):
        return (False, (
            "The tool did not return a file path. It may have encountered an error. "
            "Call the Generate Sprite Sheet tool again with the same inputs and return ONLY the absolute file path."
        ))

    try:
        sheet = Image.open(sheet_path)
    except Exception as e:
        return (False, f"Could not open sheet image at path '{sheet_path}': {e}. Return only the file path.")

    w, h = sheet.size
    _, _, x_splits, y_splits, gray = _find_grid_cuts(sheet)

    # Check split positions are near expected
    for i, sx in enumerate(x_splits):
        expected = w * (i + 1) // GRID_COLS
        if abs(sx - expected) > w * SPLIT_TOLERANCE:
            return (False, (
                f"The vertical dividing line between columns {i+1} and {i+2} "
                f"was not found near the expected position. "
                f"Draw exactly {GRID_COLS} equal-width columns separated by clear dark lines."
            ))

    for i, sy in enumerate(y_splits):
        expected = h * (i + 1) // GRID_ROWS
        if abs(sy - expected) > h * SPLIT_TOLERANCE:
            return (False, (
                f"The horizontal dividing line between rows {i+1} and {i+2} "
                f"was not found near the expected position. "
                f"Draw exactly {GRID_ROWS} equal-height rows separated by clear dark lines."
            ))

    # Check each cell has content
    x_cuts = [0] + x_splits + [w]
    y_cuts = [0] + y_splits + [h]
    for row in range(GRID_ROWS):
        for col in range(GRID_COLS):
            cell = gray[int(y_cuts[row]):int(y_cuts[row+1]), int(x_cuts[col]):int(x_cuts[col+1])]
            non_white = np.sum(cell < 240) / cell.size
            if non_white < MIN_CONTENT_FRACTION:
                return (False, (
                    f"Panel at row {row+1}, column {col+1} appears to be empty. "
                    f"Every panel must contain visible content."
                ))

    return (True, sheet_path)


# ---------------------------------------------------------------------------
# Slicing (called after guardrail passes)
# ---------------------------------------------------------------------------

def _inject_grab_chunk(png_bytes: bytes, x: int, y: int) -> bytes:
    chunk_data = struct.pack(">ii", x, y)
    chunk_type = b"grAb"
    crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF
    grab_chunk = struct.pack(">I", len(chunk_data)) + chunk_type + chunk_data + struct.pack(">I", crc)
    return png_bytes[:33] + grab_chunk + png_bytes[33:]


def _process_frame(img: Image.Image, size: int = 256) -> bytes:
    img = img.convert("RGBA")
    img = remove(img)
    img = img.resize((size, size), Image.LANCZOS)
    r, g, b, a = img.split()
    a = a.point(lambda x: 255 if x > 128 else 0)
    img = Image.merge("RGBA", (r, g, b, a))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return _inject_grab_chunk(buf.getvalue(), x=size // 2, y=size)


def slice_sprite_sheet(sheet_path: str, monster_slug: str) -> dict:
    """Slice a validated sheet into individual frame PNGs. Returns {frame_key: abs_path}."""
    sheet = Image.open(sheet_path).convert("RGBA")
    output_dir = Path("monsters") / monster_slug / "sprites_raw"
    x_inset, y_inset, _, _, _ = _find_grid_cuts(sheet)

    sprite_paths = {}
    for col, row, key, _ in FRAME_GRID:
        x0, x1 = x_inset[col]
        y0, y1 = y_inset[row]
        cell = sheet.crop((x0, y0, x1, y1))
        cell.save(output_dir / f"{key}_raw.png")

        out_path = output_dir / f"{key}.png"
        out_path.write_bytes(_process_frame(cell))
        sprite_paths[key] = str(out_path.resolve())
        print(f"    sliced {key}: {out_path}")

    return sprite_paths
