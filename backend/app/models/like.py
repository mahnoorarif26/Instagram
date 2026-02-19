from app.database import mongo
from bson import ObjectId
from datetime import datetime

class LikeModel:
    @staticmethod
    def like_post(user_id, post_id):
        """Add a like to a post"""
        # Check if already liked
        existing = mongo.db.likes.find_one({
            "user_id": ObjectId(user_id),
            "post_id": ObjectId(post_id)
        })
        
        if existing:
            return False
        
        # Create like
        like_data = {
            "user_id": ObjectId(user_id),
            "post_id": ObjectId(post_id),
            "created_at": datetime.utcnow()
        }
        
        mongo.db.likes.insert_one(like_data)
        
        # Update post like count
        mongo.db.posts.update_one(
            {"_id": ObjectId(post_id)},
            {"$inc": {"like_count": 1}}
        )
        
        return True
    
    @staticmethod
    def unlike_post(user_id, post_id):
        """Remove a like from a post"""
        result = mongo.db.likes.delete_one({
            "user_id": ObjectId(user_id),
            "post_id": ObjectId(post_id)
        })
        
        if result.deleted_count > 0:
            # Update post like count
            mongo.db.posts.update_one(
                {"_id": ObjectId(post_id)},
                {"$inc": {"like_count": -1}}
            )
            return True
        
        return False
    
    @staticmethod
    def get_user_like(user_id, post_id):
        """Check if user liked a post"""
        return mongo.db.likes.find_one({
            "user_id": ObjectId(user_id),
            "post_id": ObjectId(post_id)
        })
    
    @staticmethod
    def get_post_likes(post_id):
        """Get all likes for a post"""
        return list(mongo.db.likes.find(
            {"post_id": ObjectId(post_id)},
            {"user_id": 1, "created_at": 1}
        ).sort("created_at", -1))