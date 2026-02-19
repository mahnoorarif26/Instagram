from flask import Blueprint, render_template, redirect, url_for, session, request, jsonify
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash
from app.database import mongo
from bson import ObjectId

web_bp = Blueprint('web', __name__)


# =========================
# LOGIN REQUIRED DECORATOR
# =========================
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("web.login"))
        return f(*args, **kwargs)
    return decorated


# =========================
# ROOT
# =========================
@web_bp.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('web.home'))
    return redirect(url_for('web.login'))


# =========================
# LOGIN
# =========================
@web_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        users = mongo.db.users
        user = users.find_one({"email": email})

        if not user or not check_password_hash(user["password"], password):
            return render_template("login.html", error="Invalid credentials")

        session["user_id"] = str(user["_id"])
        session["username"] = user["username"]

        return redirect(url_for("web.home"))

    return render_template("login.html")


# =========================
# REGISTER
# =========================
@web_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        users = mongo.db.users

        users.insert_one({
            "email": request.form["email"],
            "name": request.form["name"],
            "username": request.form["username"],
            "password": generate_password_hash(request.form["password"])
        })

        return redirect(url_for("web.login"))

    return render_template("register.html")


# =========================
# HOME
# =========================
@web_bp.route("/home")
@login_required
def home():
    return render_template(
        "home.html",
        username=session["username"],
        logged_in_user=session["username"]
    )


# =========================
# PROFILE API
# =========================
@web_bp.route("/api/profile/<username>")
@login_required
def get_profile(username):
    users = mongo.db.users
    posts = mongo.db.posts

    user = users.find_one({"username": username})
    if not user:
        return jsonify({"error": "User not found"}), 404

    posts_count = posts.count_documents({"user_id": user["_id"]})

    return jsonify({
        "username": user["username"],
        "name": user.get("name", ""),
        "posts_count": posts_count
    })


# =========================
# SUGGESTIONS API
# =========================
@web_bp.route("/api/suggestions")
@login_required
def get_suggestions():
    """Get user suggestions for people to follow"""
    try:
        from app.neo4j_db import neo4j_db
        
        current_user_id = session["user_id"]
        
        # Get users that current user is already following
        following = neo4j_db.run(
            """
            MATCH (me:User {id: $uid})-[:FOLLOWS]->(u:User)
            RETURN u.id as user_id
            """,
            {"uid": current_user_id}
        )
        
        following_ids = [ObjectId(f["user_id"]) for f in following]
        following_ids.append(ObjectId(current_user_id))  # Don't suggest yourself
        
        # Get random users not being followed
        users = mongo.db.users
        suggestions = list(
            users.find(
                {"_id": {"$nin": following_ids}},
                {"username": 1, "name": 1, "profile_pic": 1}
            ).limit(5)
        )
        
        # Format suggestions
        result = []
        for user in suggestions:
            result.append({
                "user_id": str(user["_id"]),
                "username": user["username"],
                "name": user.get("name", user["username"]),
                "profile_pic": user.get("profile_pic", "")
            })
        
        return jsonify({"suggestions": result}), 200
        
    except Exception as e:
        print(f"Suggestions error: {e}")
        return jsonify({"suggestions": []}), 200


# =========================
# PROFILE PAGE
# =========================
@web_bp.route("/profile/<username>")
@login_required
def profile(username):
    return render_template(
        "profile.html",
        username=username,
        logged_in_user=session["username"]
    )


# =========================
# LOGOUT
# =========================
@web_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('web.login'))


# =========================
# HEALTH CHECK
# =========================
@web_bp.route('/api/health')
def api_health():
    return jsonify({'status': 'ok', 'service': 'instagram-web'})