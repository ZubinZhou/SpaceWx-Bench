-- Calendar, editions, trend and backup with the two history conventions.
-- The only input is event(ch,d,id,t1,t2,x,f1,f2,f3). No target values.
CREATE TABLE panels(p TEXT PRIMARY KEY, lo TEXT, hi TEXT, ch TEXT, hour INT);
INSERT INTO panels VALUES
  ('N96','1996-01-01','2012-12-31','N96',23),
  ('B01','2001-06-01','2012-12-31','B',13),
  ('B13','2013-01-01','2026-09-30','B',13),
  ('N15','2015-01-01','2022-12-29','N15',23),
  ('N24','2024-01-01','2026-09-30','N24',23),
  ('split','2024-01-01','2026-09-30','N24',23);

CREATE TABLE times AS
SELECT *, max(t1,t2) AS ready,
  d || CASE WHEN ch='B' THEN 'T13:00:00Z' ELSE 'T23:00:00Z' END AS own
FROM event WHERE ch!='N24' OR t1>=d||'T20:00:00Z';
CREATE UNIQUE INDEX by_key ON times(ch,id);
CREATE INDEX by_date ON times(ch,d);

-- The pinned events have no ambiguous ties on these ranking fields.
-- Fail on an equal top timestamp rather than picking an arbitrary value.
CREATE TABLE current_pair AS
SELECT * FROM (
  SELECT *,rank() OVER (PARTITION BY ch,d ORDER BY
       CASE WHEN ch IN ('DAYPRE','3HRCON') THEN t1 ELSE ready END DESC,
       CASE WHEN ch IN ('DAYPRE','3HRCON') THEN t2 ELSE '' END DESC) AS rn
  FROM times WHERE ready<=own
) WHERE rn=1;
CREATE UNIQUE INDEX one_current ON current_pair(ch,d);
CREATE UNIQUE INDEX past_order ON times(ch,d,ready) WHERE ch NOT IN ('DAYPRE','3HRCON');

CREATE TABLE slots AS
WITH RECURSIVE targets(p,u,hi,ch,hour) AS (
    SELECT p,lo,hi,ch,hour FROM panels UNION ALL
    SELECT p,date(u,'+1 day'),hi,ch,hour FROM targets WHERE u<hi
), dates AS (
    SELECT p,ch,u,n,hour,date(u,(CAST(ch='B' AS INTEGER)-n)||' days') AS d,rule
    FROM targets CROSS JOIN (SELECT 1 AS n UNION ALL SELECT 2 UNION ALL SELECT 3)
    CROSS JOIN (SELECT 'expire' AS rule UNION ALL SELECT 'asof')
)
SELECT rule,p,ch,u,n,d,printf('%sT%02d:00:00Z',d,hour) AS cutoff FROM dates;
CREATE UNIQUE INDEX calendar ON slots(rule,p,u,n);

CREATE TABLE previous AS
SELECT a.*,
  (SELECT i.id FROM times i WHERE i.ch=a.ch AND i.d=date(a.d,'-'||a.n||' days')
   AND i.ready<=CASE WHEN a.rule='asof' THEN a.cutoff ELSE i.own END
   ORDER BY i.ready DESC LIMIT 1) AS former,
  coalesce((SELECT i.x FROM times i WHERE i.ch=a.ch AND
   i.d BETWEEN date(a.d,'-7 days') AND date(a.d,'-1 day')
   AND i.ready<=CASE WHEN a.rule='asof' THEN a.cutoff ELSE i.own END
   ORDER BY i.d DESC,i.ready DESC LIMIT 1),100) AS backup
FROM slots a;

CREATE TABLE issued AS
WITH selected AS (
    SELECT a.*,h.x AS prior, o.id AS obs, f.id AS msg, o.x AS x,
        CASE a.n WHEN 1 THEN f.f1 WHEN 2 THEN f.f2 ELSE f.f3 END AS forecast,
        (o.id IS NOT NULL AND f.id IS NOT NULL) AS active
    FROM previous a
    LEFT JOIN times h ON h.ch=a.ch AND h.id=a.former
    LEFT JOIN current_pair o ON o.ch=CASE WHEN a.p='split' THEN '3HRCON' ELSE a.ch END AND o.d=a.d
    LEFT JOIN current_pair f ON f.ch=CASE WHEN a.p='split' THEN 'DAYPRE' ELSE a.ch END AND f.d=a.d
)
SELECT rule,p,d,u,n,cutoff,active,coalesce(obs,'') AS obs,coalesce(msg,'') AS msg,
    coalesce(former,'') AS former,coalesce(prior,'') AS prior,backup,
    CASE WHEN active=0 THEN 2*backup ELSE 2*x END AS base2,
    CASE WHEN active=0 THEN 2*backup ELSE 2*forecast END AS f2,
    CASE WHEN active=0 THEN 2*backup
      WHEN (forecast-x)*(x-prior)>0 THEN 2*forecast
      WHEN (forecast-x)*(x-prior)<0 THEN 2*x ELSE forecast+x END AS upd2
FROM selected;
CREATE UNIQUE INDEX by_target ON issued(rule,p,u,n);
