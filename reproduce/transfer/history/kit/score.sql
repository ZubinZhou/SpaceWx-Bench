-- Only after both issuance implementations agree do we add truth(u,y).
CREATE TABLE scored AS
SELECT a.*,y,abs(base2-2*y)-abs(upd2-2*y) AS g
FROM issued a LEFT JOIN truth USING(u);
CREATE UNIQUE INDEX cells ON scored(rule,p,u,n);
CREATE INDEX on_decision ON scored(rule,p,d);

CREATE TABLE triple AS
SELECT rule,p,d,min(u) AS first_u FROM scored
WHERE active=1 AND g IS NOT NULL AND p!='split'
GROUP BY rule,p,d HAVING count(DISTINCT n)=3 AND count(DISTINCT msg)=1;
CREATE UNIQUE INDEX by_triple ON triple(rule,first_u,p);
CREATE UNIQUE INDEX by_file ON triple(rule,p,d);

CREATE TABLE whole_year AS
SELECT rule,p,substr(d,1,4) AS yr FROM scored WHERE p!='split'
GROUP BY rule,p,yr HAVING count(*)=3*cast(strftime('%j',substr(d,1,4)||'-12-31') AS INT);
CREATE UNIQUE INDEX by_year ON whole_year(rule,p,yr);

CREATE TABLE paired AS
SELECT t.rule,t.p,t.d,
 CASE WHEN t.p LIKE 'B%' THEN b.p||'-'||t.p ELSE t.p||'-'||b.p END AS cell
FROM triple t JOIN triple b ON b.rule=t.rule AND b.first_u=t.first_u
WHERE (t.p LIKE 'B%')!=(b.p LIKE 'B%');
CREATE UNIQUE INDEX by_overlap ON paired(rule,p,d);

CREATE TABLE samples AS
WITH masks AS (
 SELECT rule,p,d,'all' AS cell FROM triple
 UNION ALL SELECT a.rule,a.p,a.d,b.yr FROM triple a JOIN whole_year b
 ON a.rule=b.rule AND a.p=b.p AND substr(a.d,1,4)=b.yr
 UNION ALL SELECT rule,p,d,cell FROM paired
)
SELECT rule,p,d,cell,n,base2,g,substr(d,1,7) AS m FROM masks JOIN scored USING(rule,p,d);

CREATE TABLE erasure AS
WITH ranks AS (
 SELECT *, row_number() OVER (PARTITION BY rule,p,cell,m,n ORDER BY g DESC,d) AS a,
    row_number() OVER (PARTITION BY rule,p,cell,m,base2,n ORDER BY g DESC,d) AS b FROM samples
), lumps AS (
 SELECT rule,p,cell,'file' AS method,sum(g) AS amount FROM ranks GROUP BY rule,p,cell,d
 UNION ALL
 SELECT rule,p,cell,'month',sum(g) FROM ranks GROUP BY rule,p,cell,m,a
 UNION ALL
 SELECT rule,p,cell,'refined',sum(g) FROM ranks GROUP BY rule,p,cell,m,base2,b
), ordered AS (
 SELECT *,sum(amount) OVER (PARTITION BY rule,p,cell,method) AS base,
     row_number() OVER budget AS k,sum(amount) OVER budget AS gone
 FROM lumps
 WINDOW budget AS (PARTITION BY rule,p,cell,method ORDER BY amount DESC ROWS UNBOUNDED PRECEDING)
)
SELECT rule,p,cell,method,count(*) AS files,max(base) AS total2,
    CASE WHEN max(base)<=0 THEN 0 ELSE min(CASE WHEN gone>=base THEN k END) END AS first_hit
FROM ordered GROUP BY rule,p,cell,method;
