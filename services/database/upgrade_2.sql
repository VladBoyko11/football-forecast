DROP TABLE news;
DROP VIEW IF EXISTS restart_sides;
DROP TABLE IF EXISTS restarts;
DELETE FROM sync_state WHERE resource LIKE 'context/%' OR resource LIKE 'match/%';
CREATE TABLE news(
 id INTEGER PRIMARY KEY,team_id TEXT NOT NULL REFERENCES teams,day TEXT NOT NULL,url TEXT NOT NULL,
 title TEXT NOT NULL,why TEXT NOT NULL,source TEXT NOT NULL,outlets INTEGER,impact INTEGER NOT NULL,about TEXT NOT NULL,
 is_current INTEGER NOT NULL DEFAULT 1,first_saved TEXT NOT NULL,last_saved TEXT NOT NULL,
 UNIQUE(team_id,url,day)
);
CREATE INDEX team_news ON news(team_id,day);
CREATE VIRTUAL TABLE news_search USING fts5(title,why,about,content='news',content_rowid='id',tokenize='porter unicode61 remove_diacritics 2');
CREATE TRIGGER news_added AFTER INSERT ON news BEGIN
 INSERT INTO news_search(rowid,title,why,about) VALUES(new.id,new.title,new.why,new.about);
END;
CREATE TRIGGER news_removed AFTER DELETE ON news BEGIN
 INSERT INTO news_search(news_search,rowid,title,why,about) VALUES('delete',old.id,old.title,old.why,old.about);
END;
CREATE TRIGGER news_changed AFTER UPDATE ON news BEGIN
 INSERT INTO news_search(news_search,rowid,title,why,about) VALUES('delete',old.id,old.title,old.why,old.about);
 INSERT INTO news_search(rowid,title,why,about) VALUES(new.id,new.title,new.why,new.about);
END;
CREATE TABLE context_history(
 team_id TEXT NOT NULL REFERENCES teams,kind TEXT NOT NULL,updated TEXT NOT NULL,content TEXT NOT NULL,
 PRIMARY KEY(team_id,kind,updated)
);
CREATE TABLE officials(match_id TEXT PRIMARY KEY REFERENCES matches,referee TEXT NOT NULL);
PRAGMA user_version=2;
