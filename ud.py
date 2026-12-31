import concurrent.futures
import json
import logging
import os
import random as rand
import re as regex
import threading
import time
import traceback
from datetime import datetime
from urllib.parse import parse_qs, quote, unquote, urlparse

import cloudscraper
import psycopg
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry
from lxml import etree, html
from psycopg import sql as query

import dbc

# print(os.environ)
PUBOLD = "1 hour"
try:
    # INTERVAL = int(os.environ['INTERVAL'])
    DEPLOYED = int(os.environ["DEPLOYED"])
    BOT = os.environ["BOT"]
    DCU = os.environ["DCU"]
    CHATID = os.environ["CHATID"]
    # PUBOLD = os.environ['PUBOLD']
    UD_CS = os.environ["UD_CS"]
    UD_FG = os.environ["UD_FG"]
    UD_IH = os.environ["UD_IH"]
    UD_DU = os.environ["UD_DU"]
    UD_FC = os.environ["UD_FC"]
    UD_IC = os.environ["UD_IC"]
    UD_AF = os.environ["UD_AF"]
    UD_FA = os.environ["UD_FA"]
    PULL = os.environ["PULL"]
    DEBUG = int(os.environ["DEBUG"])
    PRXY = os.environ["PRXY"]
    USE_PRXY = int(os.environ["USE_PRXY"])
    THREADS = int(os.environ["THREADS"])
    HIDE = int(os.environ["HIDE"])
except KeyError:
    INTERVAL = 3600
    from secrets import *

if DEBUG:
    logging.basicConfig(
        filename="udemy.log",
        filemode="w",
        format="%(asctime)s - %(levelname)s - %(message)s",
        level=logging.INFO,
    )


class UniqueViolation(Exception):
    pass


class Udemy:
    def __init__(self):
        self.threads = THREADS
        self.rss_head, self.rss_foot, self.html_head, self.html_foot = tuple(
            "" for _ in range(4)
        )
        self.xmlitems, self.htmlitems = [], []
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/85.0.4183.84 Safari/537.36 Vivaldi/3.3.2022.39"
        }
        self.pool = dbc.connect_pool()
        self.foundcourses, self.newcourses, self.rsscourses = set(), set(), set()
        self.oldcourses = self.getID()
        self.oldlinks = self.getLinks()
        self.tags = set()
        print(DEPLOYED, BOT, CHATID)
        self.session = requests.Session()
        adapter = HTTPAdapter(
            pool_connections=self.threads,
            pool_maxsize=self.threads * 2,
            max_retries=Retry(total=3, backoff_factor=0.3, status_forcelist=[500, 502, 503, 504]),
        )
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        self.scraper = cloudscraper.create_scraper(
            browser={"browser": "firefox", "platform": "windows", "mobile": False},
            interpreter="nodejs",
            sess=self.session,
        )
        self.proxy = {"http": PRXY, "https": PRXY}

    #
    # SQL STUFF
    #

    def addtoDB(self, idprice: list):
        # val = "('"+id + f"','https://apps.apple.com/us/app/id{id},{price}')"
        # format cid[0],price[1],image[2],title[3],desc[4],pub[5],link[6]
        sql = """INSERT INTO {}(cid,price,image,title,des,pub,link,source) values(%s,%s,%s,%s,%s,%s,%s,%s)"""
        try:
            self.sendSQL(sql, idprice)
        except UniqueViolation:
            raise Exception
        except Exception as e:
            logging.error(traceback.format_exc(), e)
            print("Couldn't Add to DB!")

    # endpoint to send SQL
    def sendSQL(self, sql: str, val=None):
        try:
            with self.pool.connection() as conn:
                with conn.transaction(): #auto close connection
                    with conn.cursor() as cur:
                        if val:
                            cur.execute(
                                query.SQL(sql).format(query.Identifier("udemy")), val
                            )
                        else:
                            cur.execute(sql)
        except psycopg.errors.UniqueViolation:
            print("Duplicate Error!")
            raise UniqueViolation
        except psycopg.DatabaseError as e:
            logging.info(f"Database error with: {sql}")
            logging.error(traceback.format_exc())
            print("Could not execute command", e.pgcode)
            raise Exception


    def closeSQL(self):
        if self.pool is not None:
            self.pool.close()

    def getID(self):
        cids = set()
        with self.pool.connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SELECT cid from udemy")
                    for row in cur.fetchall():
                        try:
                            cids.add(row[0])
                        except (ValueError, TypeError):
                            continue
        return cids

    def getLinks(self):
        links = set()
        with self.pool.connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SELECT source FROM udemy")
                    for row in cur.fetchall():
                        try:
                            links.add(row[0])
                        except (ValueError, TypeError):
                            continue
        return links

    # SQL STUFF END

    def deleteOld(self):
        # delete the ASINS older than 3 days
        delsql = "delete from udemy where pdate < NOW()-INTERVAL'3 days'"
        try:
            self.sendSQL(delsql)
        except Exception as e:
            print("Could not delete the older records", e)

    def updateOld(self):
        # update old post to published after 30 minutes
        delsql = f"UPDATE udemy SET pub = 1 WHERE pdate < NOW()-INTERVAL'{PUBOLD}' AND pub = 0"
        try:
            self.sendSQL(delsql)
        except Exception as e:
            print("Could not update the older records", e)

    def cleanDesc(self, title: str, des: str, img: str, link: str):
        alt = regex.sub(r"\[.*?\]", "", title)
        alt = alt.strip()
f
        cdesc = f"<img loading='lazy' src='{img}' alt='{alt}' class='bbc_img resized'>\
        <br>\
            {des}\
<br><br>\
<a href='#' class='bbc_link' target='_blank' rel='noopener noreferrer nofollow'><img loading='lazy' src='https://www.jucktion.com/forum/uploads/enroll-udemy.png' alt='Link to enroll in {alt}' class='bbc_img resized linker'></a><a href='https://www.jucktion.com/forum/udemy-coupon/?utm_source=forum&amp;utm_campaign=more-udemy-coupons' class='bbc_link' target='_blank' rel='noopener noreferrer nofollow'><img loading='lazy' src='https://www.jucktion.com/forum/uploads/more-udemy-coupons.png' alt='Check more free udemy coupons' class='bbc_img resized'></a>\
<br><script>let y78fg='{UD_AF}{quote(link)}&subId1=forum';</script>\
<br><br><br><sub>Please note: As an affiliate partner with Udemy, this post includes affiliate links. Purchasing any course through these links may earn me a commission, but please buy only if it aligns with your needs. Thanks for your support!</sub>"

        return cdesc

    def getUdeId(self, url: str):
        cname = urlparse(url).path.split("/")[2]
        uurl = (
            "https://www.udemy.com/api-2.0/courses/"
            + cname
            + "?fields[course]=price,title,image_480x270,description"
        )
        try:
            coupon = parse_qs(urlparse(url).query)["couponCode"][0]
        except KeyError:
            coupon = ""
        data = json.loads(self.session.get(uurl).text)
        link = "https://www.udemy.com/course/" + cname + "/?couponCode=" + coupon
        desc = self.cleanDesc(
            data["title"], data["description"], data["image_480x270"], link
        )
        return {
            "id": str(data["id"]),
            "price": (data["price"]),
            "image": str(data["image_480x270"]),
            "title": str(data["title"]),
            "desc": str(desc),
            "pub": str(1),
            "link": str(link),
            "coupon": str(coupon),
        }

    def verifyUdemy(self, url):
        uurl = (
            "https://www.udemy.com/api-2.0/courses/" + urlparse(url).path.split("/")[2]
        )
        try:
            coupon = parse_qs(urlparse(url).query)["couponCode"][0]
        except KeyError:
            coupon = ""
        # logging.info(uurl)
        try:
            response = (
                self.session.get(uurl, proxies=self.proxy).text
                if USE_PRXY
                else self.session.get(uurl).text
            )
            # if DEBUG:
            #     logging.info(f"First Response: {response}")
            data = json.loads(response)
            if "detail" not in data.keys():
                uuurl = (
                    "https://www.udemy.com/api-2.0/course-landing-components/"
                    + str(data["id"])
                    + "/me/?couponCode="
                    + str(coupon)
                    + "&components=buy_button"
                )
                logging.info(uuurl)  # check for the coupons validity
                response = (
                    self.session.get(uuurl, proxies=self.proxy).text
                    if USE_PRXY
                    else self.session.get(uuurl).text
                )
                # if DEBUG:
                #     logging.info(f"Second Response: {response}")
                try:
                    data = json.loads(response)
                    # logging.info(data) #JSON DATA
                    return data["buy_button"]["button"]["is_free_with_discount"]
                except Exception as e:
                    logging.error(
                        f"Response is not formatted: {response}, Exception: {e}"
                    )
                    return False

            else:
                logging.info(data)
                return False
        except Exception as e:
            logging.error(f"Exception occured while trying to verify {e}")

    def sendTG(self, url: str, title: str, img: str):
        data = {
            "chat_id": CHATID,
            "photo": img,
            "caption": title,
            "reply_markup": {
                "inline_keyboard": [[{"text": "Enroll on Udemy", "url": url}]]
            },
        }
        channel = f"https://api.telegram.org/bot{BOT}/sendPhoto"
        try:
            self.session.post(channel, json=data)
        except Exception as e:
            print("Telegram Post Exception logged", e)

    def sendDC(self, url: str, title: str, img: str) -> None:
        data = {
            "embeds": [
                {
                    "title": title,
                    "url": url,
                    "color": 0xA435F0,  # Udemy purple (hex: #A435F0)
                    "image": {"url": img},
                }
            ]
        }

        try:
            response = self.session.post(DCU, json=data, timeout=10)
            if response.status_code == 429:
                retry_after = response.json().get("retry_after", 1.5)
                logging.warning("Discord rate-limited. Retrying after %.2fs", retry_after)
                time.sleep(retry_after)
                self.session.post(DCU, json=data, timeout=10)
            elif response.status_code >= 400:
                logging.error(
                    "Discord webhook failed [%d]: %s", response.status_code, response.text
                )
        except Exception as e:
            logging.error("Discord Post Exception logged: %s", e)

    # Add to DB without creating html or xml pages
    def addNew(self, url: str, source: str):
        # get course details for the current url
        details = self.getUdeId(url)
        notneeded = self.oldcourses.union(self.foundcourses)
        if int(details["id"]) not in notneeded:
            # add new course id to the list
            self.foundcourses.add(int(details["id"]))
            # add the new items to db
            newtitle = (
                f"{details['title'].replace('&', 'and')} ({details['price']} to FREE)"
            )
            # format cid,price,image,title,desc,pub,link
            data = [
                details["id"],
                details["price"],
                details["image"],
                newtitle,
                details["desc"],
                details["pub"],
                details["link"],
                source,
            ]
            # print(data)
            self.addtoDB(data)

            tlink = f"https://trk.udemy.com/c/6563906/3301956/39854?u={quote(details['link'])}&subId1=telegram"
            dlink = f"https://trk.udemy.com/c/6563906/3301956/39854?u={quote(details['link'])}&subId1=discord"
            self.sendTG(tlink, newtitle, details["image"])
            self.sendDC(dlink, newtitle, details["image"])

    def checkAdd(self, url: str, source: str):
        if self.unique(url):
            try:
                if self.verifyUdemy(url):
                    if not DEPLOYED:
                        logging.info(f"FREE: {url}")
                    self.addNew(url, source)
                else:
                    logging.info(f"NOT: {url}")
            except Exception as e:
                logging.error("Exception logged", e)
        else:
            logging.info("Coupon already checked! ")

    def unique(self, url: str):
        tag = urlparse(url).path.split("/")[2]
        try:
            coupon = parse_qs(urlparse(url).query)["couponCode"][0]
            check = f"{tag},{coupon}"
            if check not in self.tags:
                self.tags.add(check)
                return True
            else:
                return False
        except Exception:
            return False

    def manageID(self):
        # self.deleteOld()
        self.cs(2)
        self.newcourses = list(self.foundcourses.difference(self.oldcourses))

    def multiThread(self, threads: int, collection: list, function):
        with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as executor:
            futures = {executor.submit(function, url): url for url in collection}
            for future in concurrent.futures.as_completed(futures):
                url = futures[future]
                try:
                    future.result()
                except Exception as exc:
                    print("%r generated an exception: %s" % (url, exc))

    def cs(self, page: int):
        collection = []
        print("Crawling CS...")
        # logging.info(f"Using Proxy: {USE_PRXY}")
        for p in range(1, page + 1):
            curl = UD_CS + "/page/" + str(p) + "/"
            re = (
                self.scraper.get(curl, proxies=self.proxy)
                if USE_PRXY
                else self.scraper.get(curl)
            )
            # with open('source.txt', 'w') as file:
            #     file.write(re.text)
            # break
            tree = html.fromstring(re.content)
            logging.info(f"Page: {p}")
            # for e in tree.xpath('//span[contains(text(),"100% OFF")]/following-sibling::a/@href'):
            for x in tree.xpath(
                '//div[@class="newsdetail newstitleblock rh_gr_right_sec"]/h2/a/@href'
            ):
                collection.append(x)
                if DEBUG:
                    logging.info(x)
        logging.info(f"{len(collection)} links found in CS")
        logging.info("Udemy links from CS tracking links:")
        collection = reversed(collection)
        self.multiThread(self.threads, collection, self.csq)

    def csq(self, source: str):
        if source not in self.oldlinks:
            rq = (
                self.scraper.get(source, headers=self.headers, proxies=self.proxy).text
                if USE_PRXY
                else self.scraper.get(source, headers=self.headers).text
            )
            q = regex.findall("""(?<=out.php?go=')(.*)(?=" class="btn_offer_block;)""", rq)
            try:
                query = f"{UD_CS}/scripts/udemy/out.php?go=" + q[0]
                if DEBUG:
                    logging.info(query)
                try:
                    re = self.scraper.get(query, headers=self.headers)
                    self.checkAdd(re.url, source)
                    if DEBUG:
                        logging.info(re.url)
                except Exception as e:
                    print("Failed: ", query)
                    logging.error(traceback.format_exc(), e)
            except IndexError:
                logging.info(f"IndexError Failure:{source}")
        else:
            logging.info("CS link already checked, skipping")

    def du(self, page: int):
        print("Crawling DU")
        collection = []
        for p in range(1, page):
            re = self.scraper.get(f"{UD_DU}/all/{str(p)}")
            if DEBUG:
                logging.info(f"{UD_DU}/all/{str(p)}")
            tree = html.fromstring(bytes(re.text, encoding="utf-8"))
            for e in tree.xpath(
                "//span[contains(@style,'text-decoration: line-through;color: rgb(33, 186, 69);')]/ancestor::div/div/a[contains(@class,'card-header')]/@href"
            ):
                collection.append(e)
        logging.info(f"DU Links found: {len(collection)}")
        self.multiThread(self.threads, collection, self.duq)

    def duq(self, source: str):
        if source not in self.oldlinks:
            if DEBUG:
                logging.info(f"Crawling: {source}")
            re = self.scraper.get(f"{UD_DU}/go/{source.split('/')[-1]}")
            tree = html.fromstring(bytes(re.text, encoding="utf-8"))
            url = tree.xpath('//a[contains(@href,"couponCode=")]/@href')[0]
            logging.info(f"Found: {url}")
            self.checkAdd(url, source)
        else:
            logging.info("DU link already checked, skipping")

    def iv(self):
        print("Crawling IH")
        re = self.scraper.get(f"{PULL}{UD_IH}/fetchdata?filter=latest")
        # logging.info(re.text)
        collection = []
        tree = html.fromstring(bytes(re.text, encoding="utf-8"))
        for e in tree.xpath('//a[contains(text(),"Enroll Now")]/@href'):
            url = e.split("u=")[1]
            collection.append(f"{url}")
        logging.info(f"IH Links found: {len(collection)}")

        self.multiThread(self.threads, collection, self.ivq)

    def ivq(self, source: str):
        if source not in self.oldlinks:
            if not DEPLOYED:
                logging.info(f"Crawling: {source}")
            self.checkAdd(source, source)
        else:
            logging.info("IV link already checked, skipping")

    def fg(self):
        print("Crawling FG...")
        re = self.scraper.get(PULL+UD_FG)
        # with open('tests/source.html', 'w') as file:
        #     file.write(re.text)
        collection = []
        tree = etree.fromstring(bytes(re.text, encoding="utf-8"))
        for e in tree.xpath("//item/link"):
            collection.append(e.text)
            if not DEPLOYED:
                logging.info(e.text)
        logging.info(f"{len(collection)} links found in FG")

        self.multiThread(self.threads, collection, self.fgq)

    def fgq(self, source: str):
        if source not in self.oldlinks:
            re = self.scraper.get(PULL+source)
            try:
                tree = html.fromstring(re.text).xpath(
                    '//a[contains(@href,"couponCode")]/@href'
                )
            except Exception:
                print("Failed(FGQ):", re.url)
                logging.error(traceback.format_exc())
            if tree:
                url = tree[0]
                self.checkAdd(url, source)
        else:
            logging.info("FG link already checked, skipping")

    def fc(self):
        print("Crawling FWC")
        re = self.scraper.get(UD_FC)
        #logging.info(re.text)
        collection = []
        try:
            if re.status_code == 200:
                tree = etree.fromstring(bytes(re.text, encoding="utf-8"))
                for e in tree.xpath('//item/link'):
                    link = e.text.replace('course','redirect')
                    if DEBUG:
                        logging.info(link)
                    collection.append(link)

        except Exception as e:
            logging.error("FWC website has failed", e)
        logging.info(f"FWC Links found: {len(collection)}")

        self.multiThread(self.threads, collection, self.fcq)

    def fcq(self, source: str):
        if source not in self.oldlinks:
            re = self.scraper.get(source)
            try:
                tree = html.fromstring(re.text).xpath(
                    '//div/a[contains(@href,"couponCode")]/@href'
                )
            except Exception:
                print("Failed(FCQ):", re.url)
                logging.error(traceback.format_exc())
            if tree:
                url = tree[0]
                if DEBUG:
                    logging.info(url)
                self.checkAdd(url, source)
        else:
            logging.info("FWC link already checked, skipping")

    def ic(self):
        print("Crawling IDC")
        re = self.scraper.get(PULL+UD_IC)
        #logging.info(re.text)
        collection = []
        tree = etree.fromstring(bytes(re.text, encoding="utf-8"))
        for e in tree.xpath('//item/link'):
            if DEBUG:
                logging.info('/'.join(e.text.split('/')[:5])+'/')
            collection.append('/'.join(e.text.split('/')[:5])+'/')

        logging.info(f"IDC Links found: {len(collection)}")

        self.multiThread(self.threads, collection, self.icq)

    def icq(self, source: str):
        if source not in self.oldlinks:
            #print(f'Source: {source}')
            try:
                re = self.scraper.get(source)
                link = re.url if "trk.udemy.com" not in re.url else unquote(re.url.split("u=",1)[1])
                #print(link)
                self.checkAdd(link, source)
            except Exception:
                print("Failed(ICQ):", re.url)
                logging.error(traceback.format_exc())
        else:
            logging.info("IDC link already checked, skipping")



if __name__ == "__main__":
    start = time.perf_counter()
    ud = Udemy()
    ud.deleteOld()
    ud.updateOld()
    # print(len(ud.oldcourses))
    # print(ud.oldcourses)
    # print(ud.rsscourses)

    if DEPLOYED:
        try:
            ud.du(5)
        except Exception as e:
            logging.error("DU website has failed", e)
        try:
            ud.iv()
        except Exception as e:
            logging.error("IH website has failed", e)
        try:
            ud.ic()
        except Exception as e:
            logging.error("IDC website has failed", e)
        try:
            ud.fc()
        except Exception as e:
            logging.error("FWC website has failed", e)
        try:
            ud.fg()
        except Exception as e:
            logging.error("FG website has failed", e)
    else:
        try:
            ud.fc()
        except Exception as e:
            logging.error("FWC website has failed", e)

    # print(ud.foundcourses)
    ud.newcourses = ud.foundcourses.difference(ud.oldcourses)
    # print(ud.newcourses)
    # ud.writeHTML()
    ud.closeSQL()
    end = time.perf_counter()
    print(
        len(ud.newcourses),
        "courses id found in",
        round((end - start) / 60, 2),
        "minutes",
    )

    if len(ud.newcourses) > 0:
        tg = (
            "https://api.telegram.org/bot"
            + BOT
            + "/sendMessage?chat_id="
            + CHATID
            + "&text="
        )
        msg = f"{len(ud.newcourses)} courses found in {round((end - start) / 60, 2)} minutes"
        ud.session.get(tg + msg)
    # if DEPLOYED == 1:
    #     print(f'waiting for: {str(round(INTERVAL/60,2))} minutes')
    #     time.sleep(INTERVAL)
