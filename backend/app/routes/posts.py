from flask import Blueprint, request, jsonify, session
from bson import ObjectId
from datetime import datetime
from functools import wraps

from app.database import mongo
from app.neo4j_db import neo4j_db

posts_bp = Blueprint("posts", __name__, url_prefix="/api/posts")

print("✅ Posts blueprint created with url_prefix='/api/posts'")


# =====================================================
# SESSION AUTH DECORATOR
# =====================================================
def api_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required"}), 401
        return f(*args, **kwargs)
    return decorated


# =====================================================
# CREATE POST
# =====================================================
@posts_bp.route("/create", methods=["POST"])
@api_login_required
def create_post():
    data = request.get_json()

    if not data or not data.get("content"):
        return jsonify({"error": "Post content required"}), 400

    posts = mongo.db.posts
    user_id = session["user_id"]
    username = session.get("username", "Unknown")

    post = {
        "user_id": ObjectId(user_id),
        "username": username,
        "content": data["content"],
        "image_url": data.get("image_url", ""),
        "likes": [],  # Array of user IDs who liked
        "like_count": 0,
        "comment_count": 0,
        "created_at": datetime.utcnow()
    }

    # Insert post into MongoDB
    result = posts.insert_one(post)
    post_id = str(result.inserted_id)

    # Create Post node + POSTED relation in Neo4j
    try:
        neo4j_db.run(
            """
            MATCH (u:User {id: $uid})
            MERGE (p:Post {id: $pid})
            SET p.created_at = datetime()
            MERGE (u)-[:POSTED]->(p)
            """,
            {
                "uid": user_id,
                "pid": post_id
            }
        )
    except Exception as e:
        print(f"Neo4j error: {e}")

    return jsonify({
        "success": True,
        "post_id": post_id
    }), 201


# =====================================================
# GET ALL POSTS (HOME FEED - FOLLOWING ONLY)
# =====================================================
@posts_bp.route("/posts", methods=["GET"])
@api_login_required
def get_all_posts():
    """
    Get posts from users that current user follows + own posts
    """
    print(f"📥 GET /api/posts/posts called")
    try:
        user_id = session["user_id"]
        print(f"✅ User ID: {user_id}")
        
        # Get list of users that current user follows from Neo4j
        try:
            following = neo4j_db.run(
                """
                MATCH (me:User {id: $uid})-[:FOLLOWS]->(u:User)
                RETURN u.id as user_id
                """,
                {"uid": user_id}
            )
            
            # Extract user IDs
            following_ids = [ObjectId(f["user_id"]) for f in following]
            print(f"✅ Following {len(following_ids)} users from Neo4j")
        except Exception as e:
            print(f"⚠️ Neo4j error: {e}")
            following_ids = []
        
        # Include own posts too
        following_ids.append(ObjectId(user_id))
        print(f"✅ Total users to fetch posts from: {len(following_ids)}")
        
        # Get posts from followed users
        posts = mongo.db.posts
        post_list = list(
            posts.find({"user_id": {"$in": following_ids}})
            .sort("created_at", -1)
            .limit(50)
        )
        
        print(f"✅ Found {len(post_list)} posts")

        # Format posts
        for post in post_list:
            post["_id"] = str(post["_id"])
            post["user_id"] = str(post["user_id"])
            post["created_at"] = post["created_at"].isoformat()
            
            # Check if current user has liked this post
            post["is_liked"] = ObjectId(user_id) in post.get("likes", [])
            
            # Convert likes array to count for response
            post["like_count"] = len(post.get("likes", []))
            post.pop("likes", None)  # Don't send full array

        return jsonify({"posts": post_list}), 200
        
    except Exception as e:
        print(f"❌ Get posts error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# =====================================================
# GET POSTS BY USERNAME
# =====================================================
@posts_bp.route("/user/<username>", methods=["GET"])
@api_login_required
def get_posts_by_username(username):
    print(f"📥 GET /api/posts/user/{username} called")
    try:
        users = mongo.db.users
        posts = mongo.db.posts
        user_id = session["user_id"]

        user = users.find_one({"username": username})
        if not user:
            print(f"❌ User not found: {username}")
            return jsonify({"posts": []}), 200

        print(f"✅ Found user: {username}, fetching posts...")
        post_list = list(
            posts.find({"user_id": user["_id"]}).sort("created_at", -1)
        )
        
        print(f"✅ Found {len(post_list)} posts for {username}")

        for post in post_list:
            post["_id"] = str(post["_id"])
            post["user_id"] = str(post["user_id"])
            post["created_at"] = post["created_at"].isoformat()
            
            # Check if current user has liked this post
            post["is_liked"] = ObjectId(user_id) in post.get("likes", [])
            post["like_count"] = len(post.get("likes", []))
            post.pop("likes", None)

        return jsonify({"posts": post_list}), 200
        
    except Exception as e:
        print(f"❌ Get user posts error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# =====================================================
# LIKE POST
# =====================================================
@posts_bp.route("/like/<post_id>", methods=["POST"])
@api_login_required
def like_post(post_id):
    """
    Like a post
    """
    try:
        user_id = session["user_id"]
        username = session.get("username", "Unknown")
        
        # Check if post exists
        post = mongo.db.posts.find_one({"_id": ObjectId(post_id)})
        if not post:
            return jsonify({"error": "Post not found"}), 404
        
        # Check if already liked
        if ObjectId(user_id) in post.get("likes", []):
            return jsonify({"message": "Already liked"}), 200
        
        # Add like to MongoDB
        mongo.db.posts.update_one(
            {"_id": ObjectId(post_id)},
            {
                "$addToSet": {"likes": ObjectId(user_id)},
                "$inc": {"like_count": 1}
            }
        )
        
        # Create LIKES relationship in Neo4j
        try:
            neo4j_db.run(
                """
                MATCH (u:User {id: $uid}),
                      (p:Post {id: $pid})
                MERGE (u)-[r:LIKES]->(p)
                SET r.timestamp = datetime()
                """,
                {
                    "uid": user_id,
                    "pid": post_id
                }
            )
        except Exception as e:
            print(f"Neo4j like error: {e}")
        
        # Create activity notification (if not own post)
        post_owner_id = str(post["user_id"])
        if post_owner_id != user_id:
            mongo.db.activities.insert_one({
                "user_id": post["user_id"],     # Who receives notification
                "actor_id": ObjectId(user_id),  # Who performed action
                "actor_username": username,
                "type": "like",
                "post_id": ObjectId(post_id),
                "timestamp": datetime.utcnow(),
                "read": False
            })
        
        return jsonify({"success": True, "message": "Post liked"}), 200
        
    except Exception as e:
        print(f"Like error: {e}")
        return jsonify({"error": str(e)}), 500


# =====================================================
# UNLIKE POST
# =====================================================
@posts_bp.route("/unlike/<post_id>", methods=["POST"])
@api_login_required
def unlike_post(post_id):
    """
    Unlike a post
    """
    try:
        user_id = session["user_id"]
        
        # Check if post exists
        post = mongo.db.posts.find_one({"_id": ObjectId(post_id)})
        if not post:
            return jsonify({"error": "Post not found"}), 404
        
        # Remove like from MongoDB
        result = mongo.db.posts.update_one(
            {"_id": ObjectId(post_id)},
            {
                "$pull": {"likes": ObjectId(user_id)},
                "$inc": {"like_count": -1}
            }
        )
        
        if result.modified_count == 0:
            return jsonify({"message": "Not liked"}), 200
        
        # Remove LIKES relationship in Neo4j
        try:
            neo4j_db.run(
                """
                MATCH (u:User {id: $uid})-[r:LIKES]->(p:Post {id: $pid})
                DELETE r
                """,
                {
                    "uid": user_id,
                    "pid": post_id
                }
            )
        except Exception as e:
            print(f"Neo4j unlike error: {e}")
        
        # Optionally: Remove like activity notification
        mongo.db.activities.delete_one({
            "user_id": post["user_id"],
            "actor_id": ObjectId(user_id),
            "type": "like",
            "post_id": ObjectId(post_id)
        })
        
        return jsonify({"success": True, "message": "Post unliked"}), 200
        
    except Exception as e:
        print(f"Unlike error: {e}")
        return jsonify({"error": str(e)}), 500


# =====================================================
# GET POST LIKES
# =====================================================
@posts_bp.route("/likes/<post_id>", methods=["GET"])
@api_login_required
def get_post_likes(post_id):
    """
    Get list of users who liked a post
    """
    try:
        post = mongo.db.posts.find_one({"_id": ObjectId(post_id)})
        if not post:
            return jsonify({"error": "Post not found"}), 404
        
        like_user_ids = post.get("likes", [])
        
        # Get user details
        users = mongo.db.users.find(
            {"_id": {"$in": like_user_ids}},
            {"username": 1, "name": 1, "profile_pic": 1}
        )
        
        user_list = []
        for user in users:
            user_list.append({
                "user_id": str(user["_id"]),
                "username": user["username"],
                "name": user.get("name", ""),
                "profile_pic": user.get("profile_pic", "")
            })
        
        return jsonify({
            "likes": user_list,
            "count": len(user_list)
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================
# DELETE POST (OWNER ONLY)
# =====================================================
@posts_bp.route("/<post_id>", methods=["DELETE"])
@api_login_required
def delete_post(post_id):
    try:
        posts = mongo.db.posts

        result = posts.delete_one({
            "_id": ObjectId(post_id),
            "user_id": ObjectId(session["user_id"])
        })

        if result.deleted_count == 0:
            return jsonify({"error": "Unauthorized or not found"}), 404
        
        # Delete from Neo4j
        try:
            neo4j_db.run(
                """
                MATCH (p:Post {id: $pid})
                DETACH DELETE p
                """,
                {"pid": post_id}
            )
        except Exception as e:
            print(f"Neo4j delete error: {e}")
        
        # Delete related activities
        mongo.db.activities.delete_many({"post_id": ObjectId(post_id)})

        return jsonify({"success": True}), 200
        
    except Exception as e:
        print(f"Delete post error: {e}")
        return jsonify({"error": str(e)}), 500


# =====================================================
# ADD COMMENT
# =====================================================
@posts_bp.route("/comment/<post_id>", methods=["POST"])
@api_login_required
def add_comment(post_id):
    """
    Add comment to a post
    """
    try:
        data = request.get_json()
        user_id = session["user_id"]
        username = session.get("username", "Unknown")
        
        if not data or not data.get("content"):
            return jsonify({"error": "Comment content required"}), 400
        
        # Check if post exists
        post = mongo.db.posts.find_one({"_id": ObjectId(post_id)})
        if not post:
            return jsonify({"error": "Post not found"}), 404
        
        # Create comment
        comment = {
            "post_id": ObjectId(post_id),
            "user_id": ObjectId(user_id),
            "username": username,
            "content": data["content"],
            "created_at": datetime.utcnow()
        }
        
        result = mongo.db.comments.insert_one(comment)
        
        # Update comment count on post
        mongo.db.posts.update_one(
            {"_id": ObjectId(post_id)},
            {"$inc": {"comment_count": 1}}
        )
        
        # Create activity notification (if not own post)
        post_owner_id = str(post["user_id"])
        if post_owner_id != user_id:
            mongo.db.activities.insert_one({
                "user_id": post["user_id"],
                "actor_id": ObjectId(user_id),
                "actor_username": username,
                "type": "comment",
                "post_id": ObjectId(post_id),
                "comment_content": data["content"][:50],
                "timestamp": datetime.utcnow(),
                "read": False
            })
        
        return jsonify({
            "success": True,
            "comment_id": str(result.inserted_id)
        }), 201
        
    except Exception as e:
        print(f"Add comment error: {e}")
        return jsonify({"error": str(e)}), 500


# =====================================================
# GET COMMENTS FOR POST
# =====================================================
@posts_bp.route("/comments/<post_id>", methods=["GET"])
@api_login_required
def get_comments(post_id):
    """
    Get all comments for a post
    """
    try:
        comments = list(
            mongo.db.comments
            .find({"post_id": ObjectId(post_id)})
            .sort("created_at", -1)
        )
        
        for comment in comments:
            comment["_id"] = str(comment["_id"])
            comment["post_id"] = str(comment["post_id"])
            comment["user_id"] = str(comment["user_id"])
            comment["created_at"] = comment["created_at"].isoformat()
        
        return jsonify({"comments": comments}), 200
        
    except Exception as e:
        print(f"Get comments error: {e}")
        return jsonify({"error": str(e)}), 500