from app.database import mongo
from app.neo4j_db import neo4j_db
from app import create_app

# Flask app context needed for MongoDB
app = create_app()

with app.app_context():
    users = mongo.db.users.find()

    for user in users:
        neo4j_db.run(
            """
            MERGE (u:User {id: $id})
            SET u.username = $username
            """,
            {
                "id": str(user["_id"]),
                "username": user["username"]
            }
        )

    print("✅ All existing users synced to Neo4j")
