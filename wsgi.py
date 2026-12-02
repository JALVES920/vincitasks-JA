from app import create_app

app = create_app()

if __name__ == "__main__":
    # Lancement local uniquement : pas de mode debug (console interactive exposée)
    # et écoute sur la seule machine locale. En production, gunicorn sert l'application.
    app.run(host="127.0.0.1", port=8000)
