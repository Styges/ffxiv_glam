import os
import lmstudio as lms
from copy import deepcopy
from enum import Enum
import scraper
from typing import List
from sqlalchemy import ForeignKey, String, JSON, Boolean, Enum as SQLEnum
from sqlalchemy.orm import Session, Mapped, DeclarativeBase, mapped_column, relationship
from sqlalchemy import create_engine

base_prompt_old = """
These are pictures of an equipment set in a game. Your goal is to describe only the {prompt} piece. Ignore all the elements also present in the default model (underwear only picture).
Use the back pictures to describe the back part of the item. Be careful not to include descriptions of elements that are not the {prompt} piece.
Describe the overall feeling of the item (for example: futuristic, ornate, holy, simple...).
If the male and female versions are significantly different, precise the differences (say nothing about it if they are the same).
Do not describe the character.
"""

base_prompt_old_dyed = "Use the differently colored versions of the entire set to specify which parts can be dyed (but not in which color they are dyed in the pictures), and which parts (if any) CANNOT be dyed (specify the color of these parts)."

class Base(DeclarativeBase):
    pass

class ArmorType(Enum):
    Head = 1
    Body = 2
    Hands = 3
    Legs = 4
    Feet = 5

class ArmorItem(Base):
    __tablename__ = 'armor_items'

    id: Mapped[int] = mapped_column(primary_key=True)
    parent_set_id: Mapped[int] = mapped_column(ForeignKey("armor_sets.id"))
    parent_set: Mapped["ArmorSet"] = relationship(back_populates="items")
    type: Mapped[ArmorType] = mapped_column(SQLEnum(ArmorType))
    name: Mapped[str] = mapped_column(String(50), default='')
    url: Mapped[str] = mapped_column(String(200), default='')
    description: Mapped[str] = mapped_column(String(1000), default='')
    pictures: Mapped[dict[str, dict[str, dict[str]]]] = mapped_column(JSON)
    
    def get_gender_pictures(self, gender):
        pictures = []
        for picture in self.pictures[gender].values(): pictures.append(picture)
        
        return pictures
    
    def get_all_pictures(self):
        return self.get_gender_pictures('male') + self.get_gender_pictures('female')
    
class ArmorSet(Base):
    __tablename__ = 'armor_sets'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30))
    url: Mapped[str] = mapped_column(String(200), default='')
    dyeable: Mapped[bool] = mapped_column(Boolean)
    pictures: Mapped[dict[str, dict[str, dict[str]]]] = mapped_column(JSON)
    items: Mapped[List["ArmorItem"]] = relationship(back_populates="parent_set")

    def __init__(self, name):
        self.name = name
        self.image_directory = 'images/' + name   
        self.dyeable = os.path.isdir(self.image_directory + '/male/dyed') or os.path.isdir(self.image_directory + '/female/dyed')

        with open(self.image_directory  + '/url.txt', 'r') as url_file: self.url = url_file.read()

        self.pictures = {}
        for view in ['front', 'back']: self.pictures[view] = self.get_piece_pictures(view)

        self.items = []
        for url in scraper.retrieve_item_urls(self.url):
            item_name, piece = scraper.retrieve_data_eorzeadb(url)
            if piece in ArmorType.__members__:
                self.items.append(ArmorItem(name=item_name, url=url, type=ArmorType[piece], pictures=self.get_piece_pictures(piece.lower())))
        
        #self.generate_item_descriptions()
    
    def get_piece_pictures(self, piece):
        pictures = {}

        for gender in ['male', 'female']:
            gender_directory = f'{self.image_directory}/{gender}'

            if len(os.listdir(gender_directory)):
                gender_pictures = {}

                for type in ['dyed', 'undyed']:
                    if not self.dyeable and type == 'dyed': continue

                    full_path = f'{gender_directory}/{type}'
                    stored_picture = ''

                    for picture in os.listdir(full_path):
                        if piece in picture:
                            stored_picture = picture
                            if 'hyur': break
                    
                    if stored_picture: gender_pictures[type] = f'{full_path}/{stored_picture}'
                    elif type != 'dyed': print(f'No picture found for {self.name} {gender} {piece} {type}')
                
                pictures[gender] = gender_pictures
        
        return pictures
    
    def get_gender_pictures(self, gender):
        pictures = []
        
        for view_pictures in self.pictures.values():
            for type_picture in view_pictures[gender].values(): pictures.append(type_picture)
        
        return pictures
    
    def get_all_pictures(self):
        return self.get_gender_pictures('male') + self.get_gender_pictures('female')
    
    def generate_item_descriptions(self):
        base_pictures = [] 
        for picture in self.get_all_pictures():
            base_pictures.append(lms.prepare_image(picture))

        for item in self.items:
            chat = lms.Chat()

            pictures = deepcopy(base_pictures)
            for picture in item.get_all_pictures():
                pictures.append(lms.prepare_image(picture))

            prompt = base_prompt_old
            if self.dyeable: prompt += base_prompt_old_dyed
            chat.add_user_message(prompt.format(prompt=item.type.name.lower()), images=pictures)
            item.description = model.respond(chat).content.strip()

#model = lms.llm("qwen/qwen3-vl-8b")
engine = create_engine("sqlite:///items.db")
# set = ArmorSet('en-fortune-tellers')
# with Session(engine) as session:  
#     session.add(set)
#     session.commit()


Base.metadata.create_all(engine)

with Session(engine) as session:  
    for directory in os.listdir('images'):
        if not os.path.isdir('images/' + directory): continue
        try:          
            set = ArmorSet(directory)
            session.add(set)
            session.commit()
        except FileNotFoundError as exception:
            print(exception)