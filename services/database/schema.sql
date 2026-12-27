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
 match_id TEXT REFERENCES matches,team_id TEXT REFERENCES teams,formation TEXT,manager TEXT,coach_id TEXT,coach TEXT,shape TEXT,
 PRIMARY KEY(match_id,team_id)
);
CREATE TABLE match_players(
 match_id TEXT, team_id TEXT, player_id TEXT REFERENCES players, slot INTEGER, position TEXT, started INTEGER,
 minutes INTEGER, goals INTEGER, assists INTEGER, name TEXT,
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
CREATE TABLE team_texts(
 team_id TEXT NOT NULL REFERENCES teams,kind TEXT NOT NULL CHECK(kind IN ('profile','coach','morale')),
 updated TEXT NOT NULL,content TEXT NOT NULL,PRIMARY KEY(team_id,kind,updated)
);
CREATE TABLE coaches(team_id TEXT PRIMARY KEY REFERENCES teams,coach_id TEXT NOT NULL,name TEXT NOT NULL,joined TEXT NOT NULL,born TEXT NOT NULL);
CREATE TABLE standings(
 season INTEGER,team_id TEXT REFERENCES teams,part TEXT CHECK(part IN ('overall','home','away')),position INTEGER,played INTEGER,
 won INTEGER,drawn INTEGER,lost INTEGER,goals_for INTEGER,goals_against INTEGER,points INTEGER,PRIMARY KEY(season,team_id,part)
);
CREATE TABLE season_stats(season INTEGER,team_id TEXT REFERENCES teams,stats TEXT NOT NULL,PRIMARY KEY(season,team_id));
CREATE TABLE fantasy_players(
 code TEXT PRIMARY KEY,id INTEGER UNIQUE,team_code TEXT NOT NULL,web_name TEXT NOT NULL,first_name TEXT,second_name TEXT,element_type INTEGER,
 status TEXT,news TEXT,news_added TEXT,chance_of_playing_next_round INTEGER,form REAL,minutes INTEGER,goals_scored INTEGER,assists INTEGER,
 expected_goals REAL,expected_assists REAL,yellow_cards INTEGER,bps INTEGER
);
CREATE INDEX fantasy_team ON fantasy_players(team_code);
CREATE TABLE player_matches(player_id TEXT REFERENCES players,kickoff TEXT,minutes INTEGER,bps INTEGER,PRIMARY KEY(player_id,kickoff));
CREATE TABLE tactics(
 slug TEXT PRIMARY KEY,kind TEXT NOT NULL CHECK(kind IN ('formation','style')),title TEXT NOT NULL,recognised_by TEXT NOT NULL,summary TEXT NOT NULL,
 strengths TEXT NOT NULL,weaknesses TEXT NOT NULL,matchups TEXT NOT NULL,advice TEXT NOT NULL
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
CREATE TABLE officials(match_id TEXT PRIMARY KEY REFERENCES matches,referee TEXT NOT NULL);
CREATE TABLE coach_spells(coach_id TEXT,coach TEXT,start TEXT,end TEXT,team_id TEXT,club TEXT,details TEXT,
 PRIMARY KEY(coach_id,start,club));
CREATE TABLE forecasts(path TEXT PRIMARY KEY,match_id TEXT REFERENCES matches,report TEXT NOT NULL);
CREATE TABLE sync_state(resource TEXT PRIMARY KEY,version TEXT NOT NULL,observed_at TEXT NOT NULL);
PRAGMA user_version=3;
