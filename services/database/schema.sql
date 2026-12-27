CREATE TABLE teams(id TEXT PRIMARY KEY, slug TEXT UNIQUE, name TEXT NOT NULL);
CREATE TABLE players(id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE matches(
 id TEXT PRIMARY KEY, kickoff TEXT NOT NULL, season INTEGER NOT NULL, competition TEXT NOT NULL,
 is_league INTEGER NOT NULL, is_friendly INTEGER NOT NULL, finished INTEGER NOT NULL,
 home_id TEXT NOT NULL REFERENCES teams, away_id TEXT NOT NULL REFERENCES teams,
 home TEXT NOT NULL, away TEXT NOT NULL, home_goals INTEGER, away_goals INTEGER, penalties TEXT,
 ground TEXT, is_neutral INTEGER NOT NULL, stage TEXT,
 CHECK (home_id <> away_id), CHECK (finished=0 OR (home_goals IS NOT NULL AND away_goals IS NOT NULL))
);
CREATE INDEX league_calendar ON matches(is_league,finished,kickoff);
CREATE INDEX home_calendar ON matches(home_id,kickoff);
CREATE INDEX away_calendar ON matches(away_id,kickoff);
CREATE TABLE match_stats(
 match_id TEXT REFERENCES matches, team_id TEXT REFERENCES teams, stats TEXT NOT NULL,
 PRIMARY KEY(match_id,team_id)
);
CREATE TABLE match_xg(match_id TEXT PRIMARY KEY REFERENCES matches,home REAL,away REAL,source TEXT);
CREATE TABLE lineups(
 match_id TEXT REFERENCES matches,team_id TEXT REFERENCES teams,formation TEXT,manager TEXT,coach_id TEXT,
 PRIMARY KEY(match_id,team_id)
);
CREATE TABLE match_players(
 match_id TEXT, team_id TEXT, player_id TEXT REFERENCES players, slot INTEGER, position TEXT, started INTEGER,
 minutes INTEGER, goals INTEGER, assists INTEGER,
 PRIMARY KEY(match_id,team_id,player_id), FOREIGN KEY(match_id,team_id) REFERENCES lineups
);
CREATE INDEX player_history ON match_players(player_id,match_id);
CREATE TABLE events(
 match_id TEXT REFERENCES matches,team_id TEXT REFERENCES teams,kind TEXT,ordinal INTEGER,details TEXT,
 PRIMARY KEY(match_id,team_id,kind,ordinal)
);
CREATE TABLE player_seasons(
 season INTEGER,player_id TEXT REFERENCES players,position TEXT,minutes INTEGER,bps INTEGER,creation REAL,
 production TEXT,PRIMARY KEY(season,player_id)
);
CREATE TABLE availability(
 player_id TEXT REFERENCES players,team_id TEXT,observed_at TEXT,status TEXT,chance INTEGER,news TEXT,news_date TEXT,
 PRIMARY KEY(player_id,observed_at)
);
CREATE INDEX squad_status ON availability(team_id,observed_at);
CREATE TABLE team_context(
 team_id TEXT PRIMARY KEY REFERENCES teams,profile TEXT NOT NULL,coach TEXT NOT NULL,morale TEXT NOT NULL
);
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
CREATE TABLE coach_spells(coach_id TEXT,coach TEXT,start TEXT,end TEXT,team_id TEXT,club TEXT,details TEXT,
 PRIMARY KEY(coach_id,start,club));
CREATE TABLE forecasts(path TEXT PRIMARY KEY,match_id TEXT REFERENCES matches,report TEXT NOT NULL);
CREATE TABLE sync_state(resource TEXT PRIMARY KEY,version TEXT NOT NULL,observed_at TEXT NOT NULL);
PRAGMA user_version=2;
