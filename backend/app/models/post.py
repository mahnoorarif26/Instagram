from datetime import datetime
from bson import ObjectId

def get_db():
    """Get MongoDB database instance"""
    from ..database import mongo
    return mongo.db

class PostModel:
    """
    Post Model for MongoDB
    Schema: { post_id, user_id, content, timestamp, comments[] }
    """
    
    @staticmethod
    def create_post(user_id, content, image_url=None, hashtags=None):
        """
        Create a new post document
        """
        db = get_db()
        
        post_data = {
            'user_id': ObjectId(user_id),
            'content': content,
            'image_url': image_url,  # Will be populated by Member 3's S3
            'comments': [],  # Array of comment IDs
            'likes': [],  # Array of user IDs who liked
            'hashtags': hashtags or [],
            'timestamp': datetime.utcnow(),
            'created_at': datetime.utcnow()
        }
        
        result = db.posts.insert_one(post_data)
        post_id = str(result.inserted_id)
        
        # Add post to user's posts array
        from .user import UserModel
        UserModel.add_post_to_user(user_id, post_id)
        
        return post_id
    
    @staticmethod
    def get_post_by_id(post_id):
        """Get post by ID"""
        db = get_db()
        try:
            return db.posts.find_one({'_id': ObjectId(post_id)})
        except:
            return None
    
    @staticmethod
    def get_user_posts(user_id, limit=20, page=1):
        """Get all posts by a specific user"""
        db = get_db()
        skip = (page - 1) * limit
        
        cursor = db.posts.find(
            {'user_id': ObjectId(user_id)}
        ).sort('timestamp', -1).skip(skip).limit(limit)
        
        return list(cursor)
    
    @staticmethod
    def get_all_posts(limit=20, page=1):
        """Get all posts (for feed)"""
        db = get_db()
        skip = (page - 1) * limit
        
        cursor = db.posts.find().sort('timestamp', -1).skip(skip).limit(limit)
        return list(cursor)
    
    @staticmethod
    def update_post(post_id, user_id, update_data):
        """Update post content"""
        db = get_db()
        
        # Ensure user owns the post
        result = db.posts.update_one(
            {'_id': ObjectId(post_id), 'user_id': ObjectId(user_id)},
            {'$set': {**update_data, 'timestamp': datetime.utcnow()}}
        )
        return result.modified_count > 0
    
    @staticmethod
    def delete_post(post_id, user_id):
        """Delete a post"""
        db = get_db()
        
        # Ensure user owns the post
        result = db.posts.delete_one(
            {'_id': ObjectId(post_id), 'user_id': ObjectId(user_id)}
        )
        
        if result.deleted_count > 0:
            # Remove post from user's posts array
            db.users.update_one(
                {'_id': ObjectId(user_id)},
                {'$pull': {'posts': post_id}}
            )
            return True
        return False
    
    @staticmethod
    def add_comment_to_post(post_id, comment_id):
        """Add comment ID to post's comments array"""
        db = get_db()
        db.posts.update_one(
            {'_id': ObjectId(post_id)},
            {'$push': {'comments': comment_id}}
        )