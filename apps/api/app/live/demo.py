"""A fixed, synthetic login application. The same PNG is displayed and analysed."""
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

STATES = ("initial", "four", "five", "defect")
QUESTIONS = {"next": "What should I test next?", "defect": "What looks wrong?",
             "boundary": "Which boundary should I check?"}


def screenshot(state):
    attempts = {"initial": 0, "four": 4, "five": 5, "defect": 5}[state]
    locked = state == "five"
    image = Image.new("RGB", (800, 400), "#f1f5f9")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((26, 24, 774, 376), 20, fill="white")

    def label(x, y, text, size=22, color="#0f172a"):
        draw.text((x, y), text, font=ImageFont.load_default(size), fill=color)

    label(56, 48, "QA LAB    /    SYNTHETIC ACCOUNT", 17, "#0f766e")
    label(56, 89, "Sign in to Demo Workspace", 34)
    label(56, 152, "demo@example.test")
    label(56, 200, f"Failed sign-in attempts: {attempts}")
    label(56, 242, "Account status: " + ("Locked" if locked else "Active"), 24,
          "#b91c1c" if locked else "#0f766e")
    draw.rounded_rectangle((56, 302, 740, 350), 10, fill="#64748b" if locked else "#0f766e")
    label(76, 312, "Sign-in blocked" if locked else "Sign in", 22, "white")
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()
