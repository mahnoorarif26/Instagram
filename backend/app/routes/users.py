from flask import Blueprint, request, jsonify, session
import bcrypt
import jwt
from datetime import datetime, timedelta
import os
from bson import ObjectId
from functools import wraps
from app.models.user import UserModel
from app.database import mongo
from app.neo4j_db import neo4j_db

users_bp = Blueprint('users', __name__)

# Session-based auth decorator for API routes
def api_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required"}), 401
        return f(*args, **kwargs)
    return decorated

# ---------- CREATE ----------
@users_bp.route('/', methods=['POST'])
def create_user():
    """
    Create a new user profile
    POST /api/users/
    Request body: {name, email, username, password}
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['name', 'email', 'username', 'password']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'Missing field: {field}'}), 400
        
        # Check if user already exists
        if UserModel.get_user_by_email(data['email']):
            return jsonify({'error': 'Email already registered'}), 409
        
        if UserModel.get_user_by_username(data['username']):
            return jsonify({'error': 'Username already taken'}), 409
        
        # Hash password
        password_hash = bcrypt.hashpw(
            data['password'].encode('utf-8'),
            bcrypt.gensalt()
        ).decode('utf-8')
        
        # Create user in MongoDB
        user_id = UserModel.create_user(
            name=data['name'],
            email=data['email'],
            username=data['username'],
            password_hash=password_hash
        )
        
        # Create user node in Neo4j
        neo4j_db.run(
            """
            MERGE (u:User {id: $id})
            SET u.username = $username, u.name = $name
            """,
            {
                "id": user_id,
                "username": data['username'],
                "name": data['name']
            }
        )
        
        # Generate JWT token
        token = jwt.encode({
            'user_id': user_id,
            'exp': datetime.utcnow() + timedelta(days=7)
        }, os.getenv('JWT_SECRET_KEY', 'dev-secret-key'), algorithm='HS256')
        
        return jsonify({
            'message': 'User created successfully',
            'user_id': user_id,
            'token': token
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ---------- READ ----------
@users_bp.route('/<user_id>', methods=['GET'])
def get_user(user_id):
    """
    Get user profile by ID
    GET /api/users/<user_id>
    """
    try:
        user = UserModel.get_user_by_id(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Remove sensitive data
        user['_id'] = str(user['_id'])
        user.pop('password_hash', None)
        
        return jsonify(user)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@users_bp.route('/username/<username>', methods=['GET'])
def get_user_by_username(username):
    """
    Get user profile by username
    GET /api/users/username/<username>
    """
    try:
        user = UserModel.get_user_by_username(username)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        user['_id'] = str(user['_id'])
        user.pop('password_hash', None)
        
        return jsonify(user)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ---------- UPDATE ----------
@users_bp.route('/<user_id>', methods=['PUT'])
@api_login_required
def update_user(user_id):
    """
    Update user profile
    PUT /api/users/<user_id>
    Request body: {name, bio, profile_pic} (optional fields)
    """
    try:
        data = request.get_json()
        
        # Only allow certain fields to be updated
        allowed_fields = ['name', 'bio', 'profile_pic']
        update_data = {k: v for k, v in data.items() if k in allowed_fields}
        
        if not update_data:
            return jsonify({'error': 'No valid fields to update'}), 400
        
        success = UserModel.update_user(user_id, update_data)
        
        if success:
            return jsonify({'message': 'User updated successfully'})
        else:
            return jsonify({'error': 'User not found or no changes made'}), 404
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ---------- DELETE ----------
@users_bp.route('/<user_id>', methods=['DELETE'])
@api_login_required
def delete_user(user_id):
    """
    Delete user profile
    DELETE /api/users/<user_id>
    """
    try:
        success = UserModel.delete_user(user_id)
        
        if success:
            return jsonify({'message': 'User deleted successfully'})
        else:
            return jsonify({'error': 'User not found'}), 404
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ---------- AUTH ----------
@users_bp.route('/login', methods=['POST'])
def login():
    """
    User login
    POST /api/users/login
    Request body: {email, password}
    """
    try:
        data = request.get_json()
        
        if not data.get('email') or not data.get('password'):
            return jsonify({'error': 'Email and password required'}), 400
        
        user = UserModel.get_user_by_email(data['email'])
        if not user:
            return jsonify({'error': 'Invalid credentials'}), 401
        
        # Verify password
        if not bcrypt.checkpw(
            data['password'].encode('utf-8'),
            user['password_hash'].encode('utf-8')
        ):
            return jsonify({'error': 'Invalid credentials'}), 401
        
        # Set session
        session['user_id'] = str(user['_id'])
        session['username'] = user['username']
        
        # Generate JWT token
        token = jwt.encode({
            'user_id': str(user['_id']),
            'username': user['username'],
            'exp': datetime.utcnow() + timedelta(days=7)
        }, os.getenv('JWT_SECRET_KEY', 'dev-secret-key'), algorithm='HS256')
        
        return jsonify({
            'message': 'Login successful',
            'user_id': str(user['_id']),
            'username': user['username'],
            'token': token
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ---------- FOLLOW/UNFOLLOW ----------
@users_bp.route("/follow/<username>", methods=["POST"])
@api_login_required
def follow_user(username):
    """
    Follow a user
    POST /api/users/follow/<username>
    """
    try:
        me_id = session.get("user_id")
        
        # Get target user
        target_user = mongo.db.users.find_one({"username": username})
        if not target_user:
            return jsonify({"error": "User not found"}), 404
        
        target_id = str(target_user["_id"])
        
        # Can't follow yourself
        if me_id == target_id:
            return jsonify({"error": "Cannot follow yourself"}), 400
        
        # Check if already following
        existing = neo4j_db.run(
            """
            MATCH (me:User {id: $me})-[r:FOLLOWS]->(u:User {id: $target})
            RETURN r
            """,
            {"me": me_id, "target": target_id}
        )
        
        if existing:
            return jsonify({"message": "Already following this user"}), 200
        
        # Create FOLLOWS relationship in Neo4j
        neo4j_db.run(
            """
            MATCH (me:User {id: $me}),
                  (u:User {id: $target})
            MERGE (me)-[:FOLLOWS]->(u)
            """,
            {"me": me_id, "target": target_id}
        )
        
        # Update follower/following counts in MongoDB
        mongo.db.users.update_one(
            {"_id": ObjectId(me_id)},
            {"$inc": {"following_count": 1}}
        )
        mongo.db.users.update_one(
            {"_id": ObjectId(target_id)},
            {"$inc": {"followers_count": 1}}
        )
        
        # Create activity notification
        mongo.db.activities.insert_one({
            "user_id": ObjectId(target_id),  # Who receives the notification
            "actor_id": ObjectId(me_id),     # Who performed the action
            "actor_username": session.get("username"),
            "type": "follow",
            "timestamp": datetime.utcnow(),
            "read": False
        })
        
        return jsonify({"success": True, "message": "User followed"}), 200
        
    except Exception as e:
        print(f"Follow error: {e}")
        return jsonify({"error": str(e)}), 500

@users_bp.route("/unfollow/<username>", methods=["POST"])
@api_login_required
def unfollow_user(username):
    """
    Unfollow a user
    POST /api/users/unfollow/<username>
    """
    try:
        me_id = session.get("user_id")
        
        # Get target user
        target_user = mongo.db.users.find_one({"username": username})
        if not target_user:
            return jsonify({"error": "User not found"}), 404
        
        target_id = str(target_user["_id"])
        
        # Delete FOLLOWS relationship in Neo4j
        result = neo4j_db.run(
            """
            MATCH (me:User {id: $me})-[r:FOLLOWS]->(u:User {id: $target})
            DELETE r
            RETURN count(r) as deleted
            """,
            {"me": me_id, "target": target_id}
        )
        
        if not result or result[0].get('deleted', 0) == 0:
            return jsonify({"error": "Not following this user"}), 400
        
        # Update follower/following counts in MongoDB
        mongo.db.users.update_one(
            {"_id": ObjectId(me_id)},
            {"$inc": {"following_count": -1}}
        )
        mongo.db.users.update_one(
            {"_id": ObjectId(target_id)},
            {"$inc": {"followers_count": -1}}
        )
        
        return jsonify({"success": True, "message": "User unfollowed"}), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@users_bp.route("/follow-status/<username>", methods=["GET"])
@api_login_required
def get_follow_status(username):
    """
    Check if current user follows target user
    GET /api/users/follow-status/<username>
    """
    try:
        me_id = session.get("user_id")
        
        target_user = mongo.db.users.find_one({"username": username})
        if not target_user:
            return jsonify({"error": "User not found"}), 404
        
        target_id = str(target_user["_id"])
        
        # Check if following
        result = neo4j_db.run(
            """
            MATCH (me:User {id: $me})-[r:FOLLOWS]->(u:User {id: $target})
            RETURN r
            """,
            {"me": me_id, "target": target_id}
        )
        
        is_following = len(result) > 0
        
        return jsonify({
            "is_following": is_following,
            "is_own_profile": me_id == target_id
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ---------- ACTIVITY FEED ----------
@users_bp.route("/activities", methods=["GET"])
@api_login_required
def get_activities():
    """
    Get activity notifications for current user
    GET /api/users/activities?limit=20
    """
    try:
        user_id = session.get("user_id")
        limit = int(request.args.get("limit", 20))
        
        activities = list(
            mongo.db.activities
            .find({"user_id": ObjectId(user_id)})
            .sort("timestamp", -1)
            .limit(limit)
        )
        
        # Format activities
        for activity in activities:
            activity["_id"] = str(activity["_id"])
            activity["user_id"] = str(activity["user_id"])
            activity["actor_id"] = str(activity["actor_id"])
            activity["timestamp"] = activity["timestamp"].isoformat()
            
            # Add post content if it's a like/comment activity
            if activity["type"] in ["like", "comment"] and "post_id" in activity:
                post = mongo.db.posts.find_one({"_id": ObjectId(activity["post_id"])})
                if post:
                    activity["post_content"] = post.get("content", "")[:50]
        
        # Mark as read
        mongo.db.activities.update_many(
            {"user_id": ObjectId(user_id), "read": False},
            {"$set": {"read": True}}
        )
        
        return jsonify({"activities": activities}), 200
        
    except Exception as e:
        print(f"Activities error: {e}")
        return jsonify({"error": str(e)}), 500

@users_bp.route("/activities/unread-count", methods=["GET"])
@api_login_required
def get_unread_count():
    """
    Get count of unread activities
    GET /api/users/activities/unread-count
    """
    try:
        user_id = session.get("user_id")
        count = mongo.db.activities.count_documents({
            "user_id": ObjectId(user_id),
            "read": False
        })
        
        return jsonify({"unread_count": count}), 200
        
    except Exception as e:
        print(f"Unread count error: {e}")
        return jsonify({"error": str(e)}), 500
    
@users_bp.route("/profile/<username>", methods=["GET"])
@api_login_required
def get_profile(username):
    user = mongo.db.users.find_one({"username": username})
    if not user:
        return jsonify({"error": "User not found"}), 404

    user_id = str(user["_id"])

    # 🔥 Neo4j = source of truth
    followers = neo4j_db.run(
        """
        MATCH (:User)-[:FOLLOWS]->(u:User {id: $uid})
        RETURN count(*) AS cnt
        """,
        {"uid": user_id}
    )[0]["cnt"]

    following = neo4j_db.run(
        """
        MATCH (u:User {id: $uid})-[:FOLLOWS]->(:User)
        RETURN count(*) AS cnt
        """,
        {"uid": user_id}
    )[0]["cnt"]

    return jsonify({
        "username": user["username"],
        "name": user.get("name", ""),
        "bio": user.get("bio", ""),
        "posts_count": mongo.db.posts.count_documents({"user_id": user["_id"]}),
        "followers_count": followers,
        "following_count": following
    }), 200