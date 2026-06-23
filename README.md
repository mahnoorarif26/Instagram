# Instagram Clone

A full-stack Instagram-like social media application built with Flask, MongoDB, and Neo4j.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask |
| Document DB | MongoDB (via Flask-PyMongo) |
| Graph DB | Neo4j (follows, likes graph) |
| Auth | Flask sessions + JWT |
| Frontend | Jinja2 templates, vanilla JS |
| Styling | Plain CSS (Instagram-inspired) |

---

## Features

- User registration and login (session-based)
- Create, view, and delete posts (text + image URL)
- Like and unlike posts
- Comment on posts
- Follow and unfollow users
- Profile pages with post/follower/following counts (Neo4j as source of truth)
- Home feed scoped to followed users + own posts
- Suggested users sidebar
- Activity/notification feed (likes, comments, follows) with unread badge

---

## Project Structure

```
backend/
├── run.py                        # App entry point
├── app/
│   ├── __init__.py               # App factory, blueprint registration
│   ├── config.py                 # Environment config (MongoDB, JWT, CORS)
│   ├── database.py               # MongoDB init + index creation
│   ├── neo4j_db.py               # Neo4j driver wrapper
│   ├── models/
│   │   ├── user.py               # UserModel (CRUD)
│   │   ├── post.py               # PostModel (CRUD)
│   │   ├── comments.py           # CommentModel (CRUD)
│   │   └── like.py               # LikeModel (CRUD)
│   ├── routes/
│   │   ├── web.py                # Page routes + suggestions API
│   │   ├── posts.py              # Post API (/api/posts/*)
│   │   └── users.py              # User API (/api/users/*)
│   ├── templates/
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── home.html
│   │   └── profile.html
│   └── scripts/
│       └── sync_users_to_neo4j.py  # One-time migration script
```

---

## Database Design

### MongoDB Collections

| Collection | Description |
|---|---|
| `users` | Profile data: name, email, username, password hash, bio, counts |
| `posts` | Post content, image URL, likes array, comment count |
| `comments` | Linked to post and user by ObjectId |
| `likes` | Per-user per-post like records |
| `activities` | Notification events (follow, like, comment) |

### Neo4j Graph

| Node / Relationship | Purpose |
|---|---|
| `(User)` | One node per registered user |
| `(Post)` | One node per created post |
| `(User)-[:FOLLOWS]->(User)` | Social graph (source of truth for counts) |
| `(User)-[:POSTED]->(Post)` | Authorship |
| `(User)-[:LIKES]->(Post)` | Like graph |

---

## API Endpoints

### Posts — `/api/posts`

| Method | Path | Description |
|---|---|---|
| POST | `/create` | Create a new post |
| GET | `/posts` | Home feed (followed users + self) |
| GET | `/user/<username>` | Posts by a specific user |
| POST | `/like/<post_id>` | Like a post |
| POST | `/unlike/<post_id>` | Unlike a post |
| GET | `/likes/<post_id>` | Users who liked a post |
| POST | `/comment/<post_id>` | Add a comment |
| GET | `/comments/<post_id>` | Get comments for a post |
| DELETE | `/<post_id>` | Delete own post |

### Users — `/api/users`

| Method | Path | Description |
|---|---|---|
| POST | `/` | Register a new user |
| POST | `/login` | Login and set session |
| GET | `/<user_id>` | Get user by ID |
| GET | `/username/<username>` | Get user by username |
| PUT | `/<user_id>` | Update profile (name, bio, profile_pic) |
| DELETE | `/<user_id>` | Delete user |
| GET | `/profile/<username>` | Profile stats (Neo4j counts) |
| POST | `/follow/<username>` | Follow a user |
| POST | `/unfollow/<username>` | Unfollow a user |
| GET | `/follow-status/<username>` | Check follow status |
| GET | `/activities` | Get activity notifications |
| GET | `/activities/unread-count` | Unread notification count |

### Web Pages

| Path | Description |
|---|---|
| `/` | Redirects to login or home |
| `/login` | Login page |
| `/register` | Registration page |
| `/home` | Main feed page |
| `/profile/<username>` | User profile page |
| `/logout` | Clear session and redirect |

---

## Setup & Installation

### Prerequisites

- Python 3.9+
- MongoDB running on `localhost:27017`
- Neo4j running on `localhost:7687`

### 1. Clone and install dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file in `backend/`:

```env
MONGO_URI=mongodb://localhost:27017/
DB_NAME=instagram_db
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=instagram123
JWT_SECRET_KEY=your-secret-key-here
```

### 3. Run the app

```bash
cd backend
python run.py
```

The app will be available at `http://localhost:5000`.

### 4. (Optional) Sync existing MongoDB users to Neo4j

If you have existing users in MongoDB that are not yet in Neo4j:

```bash
cd backend
python -m app.scripts.sync_users_to_neo4j
```

---

## Notes

- Follower and following counts displayed on profiles are read from Neo4j, not MongoDB, to ensure graph consistency.
- The home feed is filtered by the Neo4j follow graph; users with no follows will only see their own posts.
- Profile pictures are stored as URLs (S3 integration placeholder exists in the user model).
- All authentication uses Flask server-side sessions; JWT tokens are also generated on login/register for potential API client use.
