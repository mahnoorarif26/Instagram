from flask_pymongo import PyMongo
import os

# Initialize MongoDB connection
mongo = PyMongo()

def init_mongodb(app):
    """
    Initialize MongoDB connection for the Flask app
    """
    # Set MongoDB URI (should include database name)
    mongo_uri = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
    db_name = os.getenv('DB_NAME', 'instagram_db')
    
    app.config['MONGO_URI'] = f"{mongo_uri}{db_name}"
    
    # Initialize PyMongo with the app
    mongo.init_app(app)
    
    # Create indexes for performance
    create_mongodb_indexes(app)
    
    print(f"✅ MongoDB connected to database: {db_name}")
    return mongo

def create_mongodb_indexes(app):
    """
    Create necessary indexes for MongoDB collections
    """
    with app.app_context():
        # Users collection indexes
        mongo.db.users.create_index('email', unique=True)
        mongo.db.users.create_index('username', unique=True)
        
        # Posts collection indexes
        mongo.db.posts.create_index('user_id')
        mongo.db.posts.create_index([('timestamp', -1)])  # For sorting by latest
        mongo.db.posts.create_index('hashtags')
        
        # Comments collection indexes
        mongo.db.comments.create_index('post_id')
        mongo.db.comments.create_index('user_id')
        
        print("✅ MongoDB indexes created successfully")