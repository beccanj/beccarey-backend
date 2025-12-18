from fastapi import Form, File, FastAPI, UploadFile, HTTPException, Depends, status
import os
import models
from pydantic import BaseModel
from typing import Annotated, List
from database import engine, SessionLocal
from sqlalchemy.orm import Session
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from passlib.context import CryptContext
from jose import jwt, JWTError
from datetime import datetime, timedelta
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer



SECRET_KEY = "e170083d1df1ec13455583b12d0cee88a71c53c650fa9360c3bb4d265eded0aa"  #
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


#instatntiates api
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
models.Base.metadata.create_all(bind=engine)


origins = [
    "http://localhost:5173",  
    "http://127.0.0.1:5173",
    "http://localhost:5174", 
    "http://127.0.0.1:5174", 
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],   
    allow_headers=["*"],
)


class ProductBase(BaseModel):
    name: str
    description: str
    price: int

class ProductModel(ProductBase):
    id: int
    images: str 
    class Config:
        orm_mode = True

class CategoryBase(BaseModel):
    name: str

class CategoryModel(CategoryBase):
    id: int
    class Config:
        orm_mode = True


class UserBase(BaseModel):
    username: str
    


class UserCreate(BaseModel):
    username: str
    password: str

    class Config:
        orm_mode = True

class Token(BaseModel):
    access_token: str
    token_type: str

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

db_dependency = Annotated[Session, Depends(get_db)]

from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str):
    return pwd_context.hash(password)

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)
#users
# @app.post("/users/", status_code=status.HTTP_201_CREATED)
# async def create_user(user: UserBase, db: db_dependency):
#     db_user = models.User(**user.dict())
#     db.add(db_user)
#     db.commit()

# #get user
# @app.get("/users/{user_id}", status_code=status.HTTP_200_OK)
# async def read_user(user_id: int, db: db_dependency):
#     user = db.query(models.User).filter(models.User.id == user_id).first()
#     if user is None:
#         raise HTTPException(status_code=404, detail='User is not Found')
#     return user

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

@app.post("/users/", status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    try:
        existing_user = (
            db.query(models.User)
            .filter(models.User.username == user.username)
            .first()
        )
        if existing_user:
            raise HTTPException(status_code=400, detail="Username already taken")

        hashed_pw = hash_password(user.password)

        db_user = models.User(
            username=user.username,
            hashed_password=hashed_pw
        )

        db.add(db_user)
        db.commit()
        db.refresh(db_user)

        return {"id": db_user.id, "username": db_user.username}

    except HTTPException:
        # re-raise normal HTTP errors (like username already taken)
        raise

    except Exception as e:
        db.rollback()
        print("🔥 CREATE USER ERROR:", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    
    access_token = create_access_token({"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid authentication")
        user = db.query(models.User).filter(models.User.username == username).first()
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


@app.get("/users/me")
def read_current_user(current_user: models.User = Depends(get_current_user)):
    return {"id": current_user.id, "username": current_user.username}



@app.get("/users/me")
def read_current_user(current_user: models.User = Depends(get_current_user)):
    return {"id": current_user.id, "username": current_user.username}
# Create a category
@app.post("/categories/", response_model=CategoryModel)
def create_category(category: CategoryBase, db: Session = Depends(get_db)):
    db_cat = models.Category(name=category.name)
    db.add(db_cat)
    db.commit()
    db.refresh(db_cat)
    return db_cat


# Get all categories
@app.get("/categories/", response_model=List[CategoryModel])
def get_categories(db: Session = Depends(get_db)):
    return db.query(models.Category).all()
UPLOAD_DIR = "static/images"
os.makedirs(UPLOAD_DIR, exist_ok=True)


#create product
@app.post("/products", status_code=status.HTTP_201_CREATED)
async def create_product(
    name: str = Form(...),
    description: str = Form(...),
    price: int = Form(...),
    image: UploadFile = File(...),
    category_id: int = Form(...),
    db: Session = Depends(get_db)
):
    # save image
    filename = image.filename
    filepath = os.path.join(UPLOAD_DIR, filename)

    with open(filepath, "wb") as buffer:
        buffer.write(await image.read())

    # save to database
    db_product = models.Product(
        name=name,
        description=description,
        price=price,
        images=filename,
        category_id=category_id
    )

    db.add(db_product)
    db.commit()
    db.refresh(db_product)

    return db_product


#get single product
@app.get("/products/{product_id}", status_code=status.HTTP_200_OK)
async def read_product(product_id: int, db: db_dependency):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()

    if product is None:
        HTTPException(status_code=404, detail='Product not found')
    return product

#get all products
#the higher the product id, the more recent a product is, thus when product is added, it appears at the very top
@app.get("/products/", response_model=List[ProductModel])
async def read_product(db: db_dependency, skip: int = 0, limit: int = 100):
    products = (
        db.query(models.Product)
        .order_by(models.Product.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return products


#get products count
@app.get("/products/count")
def get_products_count(db: db_dependency):
    count = db.query(models.Product).count()
    return {"count": count}

#delete a product
@app.delete("/products/{product_id}", status_code=status.HTTP_200_OK)
async def delete_product(product_id: int, db: db_dependency):
    db_product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if db_product is None:
        raise HTTPException(status_code=404, detail='Product not found')
    db.delete(db_product)
    db.commit()

#edit a product
@app.patch("/products/{product_id}", status_code=status.HTTP_200_OK)
async def update_product(
    product_id: int,
    name: str = Form(None),
    description: str = Form(None),
    price: int = Form(None),
    image: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    # Find the product
    db_product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if db_product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    # Update fields if provided
    if name is not None:
        db_product.name = name
    if description is not None:
        db_product.description = description
    if price is not None:
        db_product.price = price

    # Handle new image upload
    if image is not None:
        filename = image.filename
        filepath = os.path.join(UPLOAD_DIR, filename)
        with open(filepath, "wb") as buffer:
            buffer.write(await image.read())
        db_product.images = filename

    db.commit()
    db.refresh(db_product)
    return db_product

#get products by category
@app.get("/products/category/{category_id}", response_model=List[ProductModel])
def get_products_by_category(category_id: int, db: Session = Depends(get_db)):
    return (
        db.query(models.Product)
        .filter(models.Product.category_id == category_id)
        .all()
    )
