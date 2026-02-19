from flask import Flask
from flask_cors import CORS
from .database import init_mongodb

def create_app():
    app = Flask(__name__)
    CORS(app, supports_credentials=True)

    app.config.from_object("app.config.Config")

    init_mongodb(app)

    from .routes.web import web_bp
    from .routes.posts import posts_bp
    from .routes.users import users_bp   

    app.register_blueprint(web_bp)
    app.register_blueprint(posts_bp)
    app.register_blueprint(users_bp, url_prefix="/api/users")  

    return app
