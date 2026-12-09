import reflex as rx

config = rx.Config(
    app_name="code_robot_ui",
    show_built_with_reflex=False,
    frontend_port=3000,
    backend_port=8001,
    backend_host="127.0.0.1",
    api_url="http://localhost:8001",
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
        rx.plugins.RadixThemesPlugin(),
    ],
)