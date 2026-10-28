from sqlalchemy.orm import declarative_base
from sqlalchemy import Column,Integer,String,Text

Base = declarative_base()

class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True)
    service = Column(String)
    level = Column(String)
    message = Column(Text)