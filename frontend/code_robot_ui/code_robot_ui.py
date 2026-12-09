"""Build the developer workspace for Code Robot."""

import reflex as rx

from .api_client import MAX_UPLOAD_BYTES
from .state import UPLOAD_ID, SyntaxCheckerState
from .upload_limits import create_upload_api

BLUE = "#2563eb"
BLUE_HOVER = "#1d4ed8"

PAGE_BACKGROUND = rx.color_mode_cond(light="#f5f7fb", dark="#080b10")
SURFACE = rx.color_mode_cond(light="#ffffff", dark="#111722")
OUTLINE = rx.color_mode_cond(light="#dbe3ef", dark="#283449")
SECONDARY_TEXT = rx.color_mode_cond(light="#526078", dark="#a9b5c8")

REPORT_BACKGROUND = rx.color_mode_cond(light="#ffffff", dark="#0b1020")
REPORT_TEXT = rx.color_mode_cond(light="#111827", dark="#e8eef8")
REPORT_MUTED = SECONDARY_TEXT
REPORT_BLUE = rx.color_mode_cond(light=BLUE, dark="#8ab8ff")
REPORT_ERROR = rx.color_mode_cond(light="#be123c", dark="#fda4af")

MONOSPACE = "ui-monospace, SFMono-Regular, Consolas, monospace"


def top_bar() -> rx.Component:
    """Keep branding and the theme switch in a compact header."""
    return rx.hstack(
        rx.hstack(
            rx.center(
                rx.icon("bot", size=22, color="#ffffff"),
                width="2.25rem",
                height="2.25rem",
                background=BLUE,
                border_radius="0.5rem",
            ),
            rx.text("Code Robot", size="4", weight="bold"),
            spacing="3",
            align="center",
        ),
        rx.color_mode.button(
            size="3",
            variant="ghost",
            custom_attrs={"aria-label": "Switch light and dark theme"},
        ),
        width="100%",
        justify="between",
        align="center",
        padding_bottom="1rem",
        border_bottom=f"1px solid {OUTLINE}",
    )


def introduction() -> rx.Component:
    """Welcome the visitor with a short, focused introduction."""
    return rx.vstack(
        rx.text(
            "Welcome to Code Robot",
            size="2",
            color=SECONDARY_TEXT,
        ),
        rx.heading(
            "Let's check your Python.",
            size=rx.breakpoints(initial="5", sm="6"),
        ),
        spacing="2",
        padding_y="1.5rem",
        align="start",
    )


def selected_file() -> rx.Component:
    """Identify the file currently selected in the browser."""
    return rx.cond(
        rx.selected_files(UPLOAD_ID).length() > 0,
        rx.foreach(
            rx.selected_files(UPLOAD_ID),
            lambda filename: rx.text(
                filename,
                size="2",
                weight="medium",
                overflow_wrap="anywhere",
            ),
        ),
        rx.text(
            "No file selected",
            size="2",
            color=SECONDARY_TEXT,
        ),
    )


def check_controls() -> rx.Component:
    """Keep the selected filename beside the checking actions."""
    return rx.hstack(
        rx.box(
            selected_file(),
            flex="1 1 14rem",
            min_width="0",
        ),
        rx.hstack(
            rx.button(
                "Check syntax",
                type="button",
                size="3",
                loading=SyntaxCheckerState.is_checking,
                disabled=(
                    SyntaxCheckerState.is_checking
                    | (rx.selected_files(UPLOAD_ID).length() == 0)
                ),
                on_click=SyntaxCheckerState.check_file(
                    rx.upload_files(upload_id=UPLOAD_ID)
                ),
                background=BLUE,
                color="#ffffff",
                _hover={"background": BLUE_HOVER},
            ),
            rx.button(
                "Clear",
                type="button",
                size="3",
                variant="soft",
                color_scheme="gray",
                disabled=SyntaxCheckerState.is_checking,
                on_click=SyntaxCheckerState.clear,
            ),
            spacing="3",
            align="center",
            wrap="wrap",
            max_width="100%",
            flex_shrink="0",
        ),
        spacing="3",
        align="center",
        justify="between",
        wrap="wrap",
        width="100%",
    )


def file_workspace() -> rx.Component:
    """Provide one wide area for file selection and checking."""
    return rx.vstack(
        rx.hstack(
            rx.text(
                "01",
                color=BLUE,
                font_family=MONOSPACE,
                size="2",
            ),
            rx.heading("Python file", size="3"),
            rx.spacer(),
            rx.text(
                "Python 3.15",
                size="2",
                color=SECONDARY_TEXT,
            ),
            align="center",
            spacing="3",
            width="100%",
        ),
        rx.upload.root(
            rx.vstack(
                rx.icon("file-code", size=28, color=BLUE),
                rx.text("Drop a .py file here", weight="medium"),
                rx.text(
                    "or click to choose a file",
                    size="2",
                    color=SECONDARY_TEXT,
                ),
                spacing="2",
                align="center",
            ),
            id=UPLOAD_ID,
            accept={"text/x-python": [".py"]},
            multiple=False,
            max_files=1,
            max_size=MAX_UPLOAD_BYTES,
            disabled=SyntaxCheckerState.is_checking,
            on_drop_rejected=SyntaxCheckerState.reject_upload,
            width="100%",
            padding="1.5rem 1rem",
            background=rx.color_mode_cond(
                light="#f8fbff",
                dark="#0b1220",
            ),
            border=f"1px dashed {OUTLINE}",
            border_radius="0.5rem",
            cursor="pointer",
            _hover={"border_color": BLUE},
            _focus_visible={
                "outline": f"2px solid {BLUE}",
                "outline_offset": "3px",
            },
            custom_attrs={"aria-label": "Select one Python file"},
        ),
        check_controls(),
        rx.text(
            "One .py file · Up to 1 MB · 100,000 characters",
            size="1",
            color=SECONDARY_TEXT,
        ),
        spacing="4",
        align="stretch",
        padding=rx.breakpoints(initial="1rem", sm="1.5rem"),
        width="100%",
    )


def syntax_result() -> rx.Component:
    """Present the syntax report without implying runtime correctness."""
    return rx.vstack(
        rx.hstack(
            rx.cond(
                SyntaxCheckerState.status == "valid",
                rx.icon("circle-check", size=20, color=REPORT_BLUE),
                rx.icon("circle-x", size=20, color=REPORT_ERROR),
            ),
            rx.text(
                rx.cond(
                    SyntaxCheckerState.status == "valid",
                    "No syntax errors found",
                    "Syntax error found",
                ),
                weight="medium",
            ),
            spacing="2",
            align="center",
        ),
        rx.text(
            SyntaxCheckerState.checked_filename,
            color=REPORT_MUTED,
            overflow_wrap="anywhere",
        ),
        rx.cond(
            SyntaxCheckerState.status == "syntax_error",
            rx.text(
                rx.cond(
                    SyntaxCheckerState.line,
                    rx.fragment("Line ", SyntaxCheckerState.line),
                    "Line unavailable",
                ),
                color=REPORT_BLUE,
            ),
        ),
        rx.text(
            SyntaxCheckerState.message,
            white_space="pre-wrap",
            overflow_wrap="anywhere",
        ),
        spacing="2",
        align="stretch",
    )


def diagnostic_content() -> rx.Component:
    """Hide previous reports when another file has been selected."""
    ready = rx.vstack(
        rx.text(
            "Ready for a syntax check.",
            color=REPORT_TEXT,
        ),
        rx.text(
            "Select a Python file and choose Check syntax.",
            color=REPORT_MUTED,
        ),
        spacing="2",
    )

    return rx.cond(
        SyntaxCheckerState.is_checking,
        rx.hstack(
            rx.spinner(size="2"),
            rx.text("Checking syntax..."),
            color=REPORT_BLUE,
            spacing="3",
            align="center",
        ),
        rx.cond(
            rx.selected_files(UPLOAD_ID).length() > 0,
            ready,
            rx.cond(
                SyntaxCheckerState.status == "error",
                rx.vstack(
                    rx.text(
                        "Unable to check this file",
                        color=REPORT_ERROR,
                    ),
                    rx.text(
                        SyntaxCheckerState.message,
                        overflow_wrap="anywhere",
                    ),
                    spacing="2",
                ),
                rx.cond(
                    SyntaxCheckerState.status != "idle",
                    syntax_result(),
                    ready,
                ),
            ),
        ),
    )


def diagnostics() -> rx.Component:
    """Place the full-width syntax report beneath the file controls."""
    return rx.box(
        rx.hstack(
            rx.text("Diagnostics", weight="medium"),
            rx.spacer(),
            rx.text("Syntax only", color=REPORT_MUTED),
            align="center",
            width="100%",
            padding="0.75rem 1.25rem",
            border_bottom=f"1px solid {OUTLINE}",
        ),
        rx.box(
            diagnostic_content(),
            role="status",
            min_height="10rem",
            padding="1.25rem",
        ),
        background=REPORT_BACKGROUND,
        color=REPORT_TEXT,
        font_family=MONOSPACE,
        font_size="0.875rem",
        width="100%",
    )


def index() -> rx.Component:
    """Compose the responsive developer workspace."""
    return rx.box(
        rx.box(
            top_bar(),
            introduction(),
            rx.box(
                file_workspace(),
                diagnostics(),
                background=SURFACE,
                border=f"1px solid {OUTLINE}",
                border_radius="0.75rem",
                overflow="hidden",
                width="100%",
            ),
            rx.text(
                "Your code is checked without being executed. "
                "Runtime behavior and program logic are not tested.",
                size="2",
                color=SECONDARY_TEXT,
                padding_top="1.25rem",
            ),
            width="100%",
            max_width="58rem",
            margin_x="auto",
            padding_x=rx.breakpoints(initial="1.25rem", sm="2rem"),
            padding_top="1.5rem",
            padding_bottom="3rem",
        ),
        min_height="100vh",
        background=PAGE_BACKGROUND,
    )


app = rx.App(
    api_transformer=create_upload_api(),
    head_components=[
        rx.el.link(
            rel="icon",
            href=rx.asset("favicon.ico"),
            type="image/x-icon",
        ),
    ],
)

app.add_page(
    index,
    title="Code Robot",
    description="Check the syntax of a Python file without executing it.",
)