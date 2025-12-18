from fastapi import FastAPI
from database import Base
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship

class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True)
    hashed_password = Column(String(50))  # Add this field
  


class Product(Base):
    __tablename__ = 'products'

    id= Column(Integer, primary_key=True, index=True)
    name= Column(String(50))
    description= Column(String(100))
    price= Column(Integer)
    images= Column(String(255))

    category_id = Column(Integer, ForeignKey("categories.id"))
    category = relationship("Category", back_populates="products")



class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True)

    products = relationship("Product", back_populates="category")