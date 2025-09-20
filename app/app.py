# app.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
import os

app = FastAPI(title="Graph Recos API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

NEO4J_URI = os.getenv("NEO4J_URI")           # e.g. neo4j+s://<your Aura URI>
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
POOL_SIZE = int(os.getenv("NEO4J_MAX_POOL_SIZE", "50"))

driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD),
    max_connection_pool_size=POOL_SIZE
)

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/friends-of-friends/{username}")
def friends_of_friends(username: str):
    cypher = """
    MATCH (me:User {name: $username})
    MATCH (me)-[:FRIEND]-(:User)-[:FRIEND]-(cand:User)
    WHERE cand <> me AND NOT (me)-[:FRIEND]-(cand)
    WITH cand, count(*) AS mutuals
    RETURN cand.name AS user
    ORDER BY mutuals DESC, user
    LIMIT 20
    """
    with driver.session() as s:
        recs = [r["user"] for r in s.run(cypher, username=username)]
    if not recs:
        # also verify user exists for clearer demo errors
        with driver.session() as s:
            exists = s.run("MATCH (u:User {name:$u}) RETURN u", u=username).single()
        if not exists:
            raise HTTPException(status_code=404, detail=f"User '{username}' not found")
    return {"recommendations": recs}

@app.get("/recommendations/{username}")
def recommendations(username: str):
    cypher = """
    MATCH (me:User {name:$username})

    // mutual friends
    OPTIONAL MATCH (me)-[:FRIEND]-(:User)-[:FRIEND]-(cand:User)
      WHERE cand <> me AND NOT (me)-[:FRIEND]-(cand)
    WITH me, cand, count(*) AS mutual_friends

    // shared groups
    OPTIONAL MATCH (me)-[:MEMBER_OF]->(g:Group)<-[:MEMBER_OF]-(cand)
    WITH me, cand, mutual_friends, count(DISTINCT g) AS shared_groups

    // shared likes
    OPTIONAL MATCH (me)-[:LIKES]->(p:Post)<-[:LIKES]-(cand)
    WITH cand, mutual_friends, shared_groups, count(DISTINCT p) AS shared_likes
    WHERE cand IS NOT NULL

    WITH cand,
         mutual_friends,
         shared_groups,
         shared_likes,
         (mutual_friends*2.0 + shared_groups*1.0 + shared_likes*1.5) AS score
    RETURN cand.name AS user, mutual_friends, shared_groups, shared_likes, score
    ORDER BY score DESC, user
    LIMIT 20
    """
    with driver.session() as s:
        rows = s.run(cypher, username=username).data()
    if not rows:
        raise HTTPException(status_code=404, detail=f"No candidates or user '{username}' missing")
    return {"items": rows}
