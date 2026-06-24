from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.sql import func
from .database import Base


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String, index=True)
    user_input = Column(Text)
    agent_response = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    embedding_id = Column(String, nullable=True)
    prospect_id = Column(String, nullable=True, index=True)


class Note(Base):
    __tablename__ = "notes"

    id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String, index=True)
    content = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    embedding_id = Column(String, nullable=True)
    extra = Column(Text, nullable=True)


class Prospect(Base):
    __tablename__ = "prospects"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String, unique=True, index=True)
    source = Column(String, index=True)  # "sse" | "signal" | "manual"
    name = Column(String)
    company = Column(String, nullable=True)
    title = Column(String, nullable=True)
    email = Column(String, nullable=True, index=True)
    linkedin_url = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    extra = Column(Text, nullable=True)


class Interaction(Base):
    __tablename__ = "interactions"

    id = Column(Integer, primary_key=True, index=True)
    prospect_id = Column(String, index=True)
    channel = Column(String)       # "linkedin" | "email"
    direction = Column(String)     # "outbound" | "inbound"
    content = Column(Text)
    source = Column(String)        # "sse" | "signal" | "manual"
    sequence_name = Column(String, nullable=True)
    sequence_step = Column(Integer, nullable=True)
    reply_intent = Column(String, nullable=True)   # populated on inbound: interested|objection|…
    reply_summary = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    embedding_id = Column(String, nullable=True)
