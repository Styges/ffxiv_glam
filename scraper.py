import requests as r
from bs4 import BeautifulSoup
import os
from time import sleep
    
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/111.0.0.0 Safari/537.36'}

def scrape_search_page(soup):
    for img in soup('img', 'collection-image'):
        if img.parent.get('class') == ['hover-toggle']: continue
        
        article = img.parent
        while article.name != 'article': article = article.parent

        gearset_url = 'https://ffxiv.eorzeacollection.com' + article.find('a', 'collection-image').get('href')
        scrape_gearset_page(gearset_url)

def scrape_gearset_page(url):
    directory_name = 'images/' + url.split('/')[-1]+ '/'
    for sex in ['male', 'female']:
        for dyed in ['dyed', 'undyed']:
            full_path = directory_name + sex + '/' + dyed
            if not os.path.isdir(full_path):
                os.makedirs(full_path)

    response = r.get(url, headers=headers)
    soup = BeautifulSoup(response.text, 'html.parser')
    img_box = [soup.find('div', 'mt-2 pt-2 pb-0')]
    if not img_box[0]:
        img_box = soup('div', 's-gearset-details-new-gallery')
    
    for box in img_box:
        for image in box('img'):
            src = image.get('src')
            if 'no-preview' in src or src == '/resources/icons/ffxiv/visor.png': continue

            target_path = directory_name + ('female' if 'female' in src else 'male') + '/' + ('dyed' if 'dyed' in src else 'undyed') + '/' + src.split('/')[-1]

            if not os.path.isfile(target_path):
                f = open(target_path, 'wb')
                f.write(r.get(src).content)
                f.close()
    
    f = open(directory_name + '/url.txt','w')
    f.write(url)
    f.close()

    for sex in ['male', 'female']:
        for dyed in ['dyed', 'undyed']:
            if not len(os.listdir(directory_name + sex + '/' + dyed)):
                os.rmdir(directory_name + sex + '/' + dyed)

def retrieve_item_urls(url):
    response = r.get(url, headers=headers)
    soup = BeautifulSoup(response.text, 'html.parser')
    i = 0
    urls = []

    for item in soup('a', 'eorzeadb_link'):
        if not set(item.parent.get('class')).intersection(set(['list-item-title', 'c-gear-slot-item'])):
            continue

        urls.append(item.get('href'))

        i += 1
        if i == 5: break
    
    #ajouter erreur si urls vide

    return urls

def retrieve_data_eorzeadb(url):
    response = r.get(url, headers=headers)
    soup = BeautifulSoup(response.text, 'html.parser')
    name = soup.find('h2', 'db-view__item__text__name').text.strip()
    piece = soup.find('p', 'db-view__item__text__category').text.strip()
    
    return name, piece

def scrape_images():
    url = "https://ffxiv.eorzeacollection.com/gearsets"
    if not os.path.isdir('images'):
        os.makedirs('images')
    next_button = None
    while not next_button or 'is-disabled' not in next_button.get('class'):
        response = r.get(url, headers=headers)
        soup = BeautifulSoup(response.text, 'html.parser')

        scrape_search_page(soup)

        sleep(5)

        next_button = soup.find('a', 'pagination-next')
        if next_button:
            url = 'https://ffxiv.eorzeacollection.com/gearsets' + next_button.get('href')
        else:
            break

        print('next page')
