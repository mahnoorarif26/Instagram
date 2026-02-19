from datetime import datetime
from bson import ObjectId

def get_db():
    """Get MongoDB database instance"""
    from app.database import mongo
    return mongo.db

class UserModel:
    """
    User Profile Model for MongoDB
    Schema: { user_id, name, email, username, password_hash, posts[], bio, profile_pic }
    """
    
    @staticmethod
    def create_user(name, email, username, password_hash):
        """
        Create a new user document
        """
        db = get_db()
        
        user_data = {
            'name': name,
            'email': email,
            'username': username,
            'password_hash': password_hash,
            'profile_pic': '',  # Will be integrated with S3 later
            'bio': '',
            'posts': [],  # Array of post IDs that user created
            'posts_count': 0,
            'followers_count': 0,
            'following_count': 0,
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }
        
        result = db.users.insert_one(user_data)
        return str(result.inserted_id)
    
    @staticmethod
    def get_user_by_id(user_id):
        """Get user by ID"""
        db = get_db()
        try:
            return db.users.find_one({'_id': ObjectId(user_id)})
        except Exception as e:
            print(f"Error getting user by ID: {e}")
            return None
    
    @staticmethod
    def get_user_by_email(email):
        """Get user by email"""
        db = get_db()
        return db.users.find_one({'email': email})
    
    @staticmethod
    def get_user_by_username(username):
        """Get user by username"""
        db = get_db()
        return db.users.find_one({'username': username})
    
    @staticmethod
    def update_user(user_id, update_data):
        """Update user profile"""
        db = get_db()
        update_data['updated_at'] = datetime.utcnow()
        
        result = db.users.update_one(
            {'_id': ObjectId(user_id)},
            {'$set': update_data}
        )
        return result.modified_count > 0
    
    @staticmethod
    def delete_user(user_id):
        """Delete user profile"""
        db = get_db()
        result = db.users.delete_one({'_id': ObjectId(user_id)})
        return result.deleted_count > 0
    
    @staticmethod
    def add_post_to_user(user_id, post_id):
        """Add post ID to user's posts array and increment posts_count"""
        db = get_db()
        db.users.update_one(
            {'_id': ObjectId(user_id)},
            {
                '$push': {'posts': post_id},
                '$inc': {'posts_count': 1}
            }
        )