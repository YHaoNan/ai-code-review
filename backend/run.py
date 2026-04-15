from code_review_platform.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host=str(app.config["APP_HOST"]), port=int(app.config["APP_PORT"]))
