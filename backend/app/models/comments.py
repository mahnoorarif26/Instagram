from datetime import datetime
from bson import ObjectId

def get_db():
    """Get MongoDB database instance"""
    from ..database import mongo
    return mongo.db

class CommentModel:
    """
    Comment Model for MongoDB
    """
    
    @staticmethod
    def create_comment(post_id, user_id, content):
        """
        Create a new comment
        """
        db = get_db()
        
        comment_data = {
            'post_id': ObjectId(post_id),
            'user_id': ObjectId(user_id),
            'content': content,
            'timestamp': datetime.utcnow(),
            'created_at': datetime.utcnow()
        }
        
        result = db.comments.insert_one(comment_data)
        comment_id = str(result.inserted_id)
        
        # Add comment to post's comments array
        from .post import PostModel
        PostModel.add_comment_to_post(post_id, comment_id)
        
        return comment_id
    
    @staticmethod
    def get_comments_by_post(post_id, limit=20, page=1):
        """Get all comments for a post"""
        db = get_db()
        skip = (page - 1) * limit
        
        cursor = db.comments.find(
            {'post_id': ObjectId(post_id)}
        ).sort('timestamp', -1).skip(skip).limit(limit)
        
        return list(cursor)
    
    @staticmethod
    def delete_comment(comment_id, user_id):
        """Delete a comment (only by owner)"""
        db = get_db()
        
        result = db.comments.delete_one(
            {'_id': ObjectId(comment_id), 'user_id': ObjectId(user_id)}
        )
        return result.deleted_count > 0