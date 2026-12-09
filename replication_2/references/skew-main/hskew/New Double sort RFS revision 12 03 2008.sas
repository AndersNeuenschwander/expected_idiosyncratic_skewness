/* orignial file from Keith: skew_forecast.sas */

/* OPTIONS - search for <<>>
** the frequency of skewness
** remember to add appropraite constant when mergeing in predicted values
** the frequency of ivol
** ommision of small firms
** skewness prediction model 
*/


options linesize=175;
libname skew "c:\research\skew";                                                                                                                                                                                                                                                                                                                                                                                                                                                 
libname skew1 "c:\research\skew\data";                                                                                                                                                                                                                                                                                                                                                                                                                                           
libname skewdd "c:\research\skew\dd";   
libname skewdd_n "c:\research\skew\dd\new";        
libname skew1a_c "c:\research\skew\data\iv\CAPM";   
libname skewds "c:\research\skew\data\iv\CAPM\doublesort";   
libname skewiv "c:\research\skew\idio_vol";   

/* Don't need to do this anymore skip down to read in skewiv.dat2_orig */
data dat2_orig;
 set skew1a_c.C1m; 
 v = v/100;
 v_6mo = v_6mo/100;
 v_1yr = v_1yr/100;
 v_2yr = v_2yr/100;
 v_5yr = v_5yr/100;
 v_10yr = v_10yr/100;
 sm_skew_n=skew_5yr;   /*<<>>*/ /* Frequency of Skewness REMEMBER to add appropriate constant below if you change this! */
 f_sm_skew_n=skew_5yr_f;
/* v=v_5yr;*/					/*<<>>*/	/* Frequency of ivol v by default is one month*/
 lage=nm-dt0;
 drop load_mkt load_smb load_hml dt0 bm Intercept  mkt_capm mkt_c smb_c hml_c mkt_capm_c;
 drop d1-d29; 
 drop dt; 
 /* drop mkt smb hml; */
 /*if v lt .0000000000001 then delete;*/
 /*if v gt 25 then delete;*/
 /*if lprc lt 0.57 then delete;*/ /*delete firms with prices less than $2 */
 date=nm;
 nm=nm+1;
 date=date+1; 
 run;


data dat2_orig; set dat2_orig;  
if FF30 = . then FF30=30; 
if FF30 = 3 then FF30 = 30;
if FF30 = 18 then FF30 = 30;
if FF30 = 2 then FF30 = 1;
if FF30 = 16 then FF30 = 30;
if FF30 = 17 then FF30 = 30;
ARRAY dummys {*} 3. in_1 - in_30;                                                                                                                                                                                                                                                                                                                                                                                                                                      
	DO i=1 TO 30;                                                                                                                                                                                                                                                                                                                                                                                                                                                        
		dummys(i) = 0;                                                                                                                                                                                                                                                                                                                                                                                                                                                     
	END;                                                                                                                                                                                                                                                                                                                                                                                                                                                                 
dummys( FF30 ) = 1;                                                                                                                                                                                                                                                                                                                                                                                                                                                     
drop d1-d30;
drop in_3 in_18 in_2 in_16 in_17;
run; 
/*start here now */
data dat2_orig; set skewiv.dat2_orig;
sm_skew_n=skew_5yr;   /*<<>>*/ /* Frequency of Skewness REMEMBER to add appropriate constant below if you change this! */
f_sm_skew_n=skew_5yr_f;

run;
 


 proc sort data=dat2_orig; by date;
 run;

data crspdt;
 infile 'c:\research\skew\dd\new\crsp_dt.txt';
 input dt date;
 proc sort; by date;
 
data dat;
 merge dat2_orig crspdt;
 by date;
 if ret=. then delete;
 nasd1 = nasd*turn;
 drop yyyymmdd;
 run;


data dat;
 merge dat crspdt;
 by date;
 if ret=. then delete;
 drop yyyymmdd;
 run;

/*---------------------------------------*/ 
/* get size ranks for prediction regression */
proc sort data= dat; 
by date size; 
run;
proc rank data = dat groups = 3 out = dat;
 var size;
 by date;
 ranks sizrank;
 run;
data dat; set dat;  
sizrank1 = sizrank + 1;
 ARRAY dummys {*} 3. sz_1 - sz_3;                                                                                                                                                                                                                                                                                                                                                                                                                                      
	DO i=1 TO 3;                                                                                                                                                                                                                                                                                                                                                                                                                                                        
		dummys(i) = 0;                                                                                                                                                                                                                                                                                                                                                                                                                                                     
	END;                                                                                                                                                                                                                                                                                                                                                                                                                                                                 
dummys( sizrank1 ) = 1;  
drop i sizrank1 sz_3;
if date lt 685 then nasd = 0;
if date lt 685 then nasd1 = 0;
run; 
/*choose which exchange */ 
/*
data dat_temp (keep = skew_5yr v_5yr mom turn ); set dat;
if date lt 685 then delete;
run;
*/
/*---------------------------------------*/ 
/* get predicted values of skewness */
proc sort data= dat; by date; 
 run;
/*data skewdd_n.pdat;
 set skewdd_n.dat4;
/* if (f_sm_skew_n=.) or (sm_skew_n=.) or (lsize=.) or (lprc=.) then delete;*/ 
 /*if (f_sm_skew_n=.) or (sm_skew_n=.) or (lret=.) or (mom=.) or (v=.) then delete; 
 drop i in_30;
 run;*/

proc reg noprint data=dat outest=models rsquare ;
/*model f_sm_skew_n = sm_skew_n lprc lsize ; by date;*/
/*model skew_5yr_f = lprc in_: ; */
/*model f_sm_skew_n = sm_skew_n lprc lsize ;*/
/*model f_sm_skew_n = sm_skew_n lprc lsize ;*/
model skew_5yr_f =   skew_5yr v_5yr mom turn in_: nasd nasd1 sz_1 sz_2 ;
by date;
run;

data models1; 
 set models;
 b_I=Intercept;

 b_skew_5yr=skew_5yr;
 b_v_5yr=v_5yr;
 b_mom =mom;
 b_turn =turn;
 b_sz1=sz_1; 
 b_sz2=sz_2; 
 b_nasd=nasd;
 b_nasd1=nasd1;

/*
 b_nasd=nasd;
 b_sz2=sz_2; b_sz3=sz_3;  b_sz4=sz_4; 
 b_lret=lret;
 b_mom =mom;
 b_turn =turn;
 b_pct_held =pct_held;
 b_numsic =numsic;
*/
 
/* b_lprc=lprc; b_lsize=lsize; b_sm_skew_n =sm_skew_n; */

 b_in1=in_1;  b_in4=in_4;  b_in5=in_5; b_in6=in_6; b_in7=in_7; b_in8=in_8; b_in9=in_9; b_in10=in_10;
 b_in11=in_11;  b_in12=in_12;  b_in13=in_13; b_in14=in_14; b_in15=in_15; b_in19=in_19; b_in20=in_20; b_in21=in_21;
 b_in22=in_22;  b_in23=in_23;  b_in24=in_24;  b_in25=in_25; b_in26=in_26; b_in27=in_27; b_in28=in_28; b_in29=in_29;

 date=date+60;
 /* keep date b_I b_lret b_mom b_v b_turn b_pct_held b_numsic b_in: b_sk: b_v:  ;*/
 /* keep date b_I b_lprc b_lsize b_in: b_sk: b_v: b_lret ;*/
 keep date b_: _RSQ_ ;
 run;
 
 proc sort data=models1; by date;
 run;

data pred; 
 merge dat models1;
 by date;
 
py= b_I + b_in1*in_1 + b_in4*in_4 + b_in5*in_5 + b_in6*in_6 + b_in7*in_7
    + b_in8*in_8 + b_in9*in_9 + b_in10*in_10 + b_in11*in_11 + b_in12*in_12 + b_in13*in_13 + b_in14*in_14 + b_in15*in_15 + b_in19*in_19 
    + b_in20*in_20 + b_in21*in_21 + b_in22*in_22 + b_in23*in_23 + b_in24*in_24 + b_in25*in_25 + b_in26*in_26 + b_in27*in_27 + b_in28*in_28
    + b_in29*in_29
    + b_skew_5yr*skew_5yr
	+ b_v_5yr*v_5yr
 	+ b_sz1*sz_1 + b_sz2*sz_2
	+ b_mom*mom + b_turn*turn
	+ b_nasd*nasd + b_nasd1*nasd1;
 
 /*
	   + b_mom*mom + b_turn*turn

	+ b_nasd*nasd
	+ b_sz2*sz_2 + b_sz3*sz_3 + b_sz4*sz_4
	py=b_I  + b_lret*lret + b_mom*mom + b_v*v + b_turn*turn + b_pct_held*pct_held + b_numsic*numsic 
	+ b_skew_n*skew + b_skew_6m*skew_6mo + b_skew_1yr*skew_1yr + b_skew_2yr*skew_2yr + b_skew_5yr*skew_5yr
	+ b_v*v + b_v_6m*v_6mo + b_v_1yr*v_1yr + b_v_2yr*v_2yr + b_v_5yr*v_5yr
    + b_in1*in_1 + b_in4*in_4 + b_in5*in_5 + b_in6*in_6 + b_in7*in_7
    + b_in8*in_8 + b_in9*in_9 + b_in10*in_10 + b_in11*in_11 + b_in12*in_12 + b_in13*in_13 + b_in14*in_14 + b_in15*in_15 + b_in19*in_19 
    + b_in20*in_20 + b_in21*in_21 + b_in22*in_22 + b_in23*in_23 + b_in24*in_24 + b_in25*in_25 + b_in26*in_26 + b_in27*in_27 + b_in28*in_28
    + b_in29*in_29;
 */
 /*py=b_I + b_lprc*lprc + b_lsize*lsize + b_sm_skew_n*sm_skew_n;*/
 /*
     + b_in1*in_1 + b_in4*in_4 + b_in5*in_5 + b_in6*in_6 + b_in7*in_7
     + b_in8*in_8 + b_in9*in_9 + b_in10*in_10 + b_in11*in_11 + b_in12*in_12 + b_in13*in_13 + b_in14*in_14 + b_in15*in_15 + b_in19*in_19 
     + b_in20*in_20 + b_in21*in_21 + b_in22*in_22 + b_in23*in_23 + b_in24*in_24 + b_in25*in_25 + b_in26*in_26 + b_in27*in_27 + b_in28*in_28
     + b_in29*in_29;
 */
 if py=. then delete;
 run;


data pred;
 set pred;
 keep dt date permno ret py v size sm_skew_n lage lsize f_sm_skew_n nasd;
 if date lt 685 then delete;   /* Use Jan 1983 as base */
 run;
 proc sort; by dt;
run;
proc means; title'pred';
     
data Imp_dat_2y_p2 (keep = permno date pskew nasd); set pred;
pskew = py;
run;
data skewdd_n.Imp_dat_2y_p2; set Imp_dat_2y_p2;
run;

/*Imp_dat_5y_p2 is base predicted skewness*/
/*Imp_dat_5y_nyse is only NYSE predicted skewness*/
/*Imp_dat_5y_nasd is only NASDAQ predicted skewness*/
/*---------------------------------------*/ 
/* first rank by predicted skewness */
proc rank data = pred groups = 5 out = skewdat;
 var py;
 by dt;
 ranks skewrank;

proc sort; by dt skewrank;

proc means data=skewdat noprint;
 by dt skewrank;
 weight size;
 output out=skewret mean(ret)=ret;

proc sort data=skewret; by skewrank;

proc means data=skewret noprint;
 by skewrank;
 output out=outtmp mean(ret)=ret skew(ret)=skew std(ret)=stdev median(ret)=median;

proc print data=outtmp; title'average returns of unconditional skew portfolios';

proc means data=skewdat noprint;
 by dt skewrank;
 output out=outtmp mean(sm_skew_n lsize lage v ret)=fskew lsize lage v aret median(ret)=medret;

proc sort data=outtmp; by skewrank;

proc means data=outtmp noprint;
 by skewrank;
 output out=outtmp mean(fskew lsize lage v medret aret)=fskew lsize lage v medret aret median(medret)=mmedret;
 
 proc print data=outtmp; title'characteristics of unconditional skew portfolios';
run;


proc sort data=skewret; by dt;

/*---------------------*/
/* Conditional asset pricing Tests */

data FF;
 infile'c:\research\skew\FFm.txt' firstobs=5;
 input dt mkt smb hml rf;
 proc sort; by dt;

data skewret;
 merge skewret FF;
 by dt; 
 if ret=. then delete;
 ret=ret-rf; proc means; title'';

proc sort data=skewret; by skewrank;

proc reg noprint data=skewret outest=models rsquare tableout;
model ret = mkt; by skewrank;
model ret = mkt smb hml; by skewrank;

/*-------------*/
data capm;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL1';
 keep skewrank _type_ intercept;

proc print data=capm; title'CAPM alphas of unconditional skew portfolios';
/*-------------*/
data FFalpha;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL2';
 keep vvrank _type_ intercept;

proc print data=FFalpha; title'FF alphas of unconditional skew portfolios';
/*------------------------------------------------------------------*/
 proc sort data=skewdat; by dt skewrank;
 
/* then rank by vol */ 
proc rank data = skewdat groups = 5 out = dualdat;
 var v;
 by dt skewrank;
 ranks vrank;
 
proc sort; by dt skewrank vrank; 
run;
/*---------------------------------------*/ 
/* vw returns for 25 portfolios each date */
proc means data=dualdat noprint;
 by dt skewrank vrank;
 weight size;
 output out=sport mean(ret)=ret sum(size)=psize;
 run;
 
data sport;
 set sport;
 sfreq=_freq_;
 keep dt skewrank vrank sfreq ret psize;
 
proc sort; by dt vrank;

/* 5 conditional portfolios sorted by v */
proc means data=sport noprint;
 by dt vrank;
 weight psize;
 output out=cvport mean(ret)=vret;
 
 data cvport;
  set cvport;
  keep dt vrank vret; proc means;title''; 
  
 proc sort; by vrank;

proc means data=cvport noprint;
 by vrank;
 output out=pskew skewness(vret)=skew mean(vret)=vret std(vret)=stdev median(vret)=median;
 
 proc print data=pskew; title'portfolio skewness and mean returns of conditionally sorted v portfolios';
 
 
/*----------------------------------------------------*/
/* characteristics of conditional v portfolios */
proc sort data=dualdat; by dt skewrank vrank;

proc means data=dualdat noprint;
 by dt skewrank vrank;
 output out=char mean(sm_skew_n lage lsize v)=fskew age lsize v median(ret)=medret;

proc sort data=char; by vrank;

proc means data=char noprint;
 by vrank;
 output out=outtmp mean(fskew age lsize v medret)=fskew age lsize v medret;

proc print data=outtmp; title'characteristics of conditional skew portfolios';
   
/*---------------------------------------*/
/* create 1-5 portfolio */ 
data d0;
 set cvport;
 if vrank=0;
 vret0=vret;
 keep dt vret0; 
 proc sort; by dt;
 
data d4;
 set cvport;
 if vrank=4;
 vret4=vret;
 keep dt vret4;
 proc sort; by dt;
 
data d5;
 merge d0 d4;
 by dt;
 vret=vret0-vret4;
 vrank=5; 
 keep dt vrank vret;
 
proc means data=d5 noprint;
output out=tmp mean(vret)=vret t(vret)=tstat;

proc print data=tmp; title'Mean of conditional 1-5 portfolio';

 
data cvport;
 set cvport d5;
 proc sort; by vrank; 
/*---------------------------------------*/ 
/* conditional asset pricing tests */ 
 
 proc sort data=cvport; by dt;
 
data cvport;
 merge cvport FF;
 by dt;
 if vret=. then delete;
 if not(vrank=5) then vret=vret-rf;

proc sort data=cvport; by vrank;

proc means data=cvport noprint; 
	by vrank;
	output out=ucm mean(vret)=vret t(vret)=tvret;

proc print data=ucm; title'excess returns of conditionally sorted portfolios';
 
proc reg noprint data=cvport outest=models rsquare tableout;
model vret = mkt; by vrank;
model vret = mkt smb hml; by vrank;

/*-------------*/
data capm;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL1';
 keep vrank _type_ intercept;

proc print data=capm; title'CAPM alphas of conditional v portfolios';
/*-------------*/
data FFalpha;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL2';
 keep vrank _type_ intercept;

proc print data=FFalpha; title'FF alphas of conditional v portfolios';
/*-------------------------------------------------------------------------------------*/ 
/* now first sort by v */ 
 
proc rank data = pred groups = 5 out = vdat;
 var v;
 by dt;
 ranks vvrank;
 proc sort; by dt vvrank; 

/*---------------------------------------*/ 
/* 5 unconditional sorts on v */

proc means data=vdat noprint;
 by dt vvrank;
 weight size;
 output out=uvport mean(ret)=vret; 
 
data uvport;
 set uvport;
 keep dt vvrank vret; 
 proc sort; by dt vvrank;

proc means data=vdat noprint;
 by dt vvrank;
 output out=uvport2 mean(sm_skew_n lage lsize v)=fskew age lsize v median(ret)=medret; 

data uvport2;
 set uvport2;
 keep dt vvrank fskew age lsize v medret;
 proc sort; by dt vvrank;

data uvport;
 merge uvport uvport2;
 by dt vvrank;

 proc sort; by vvrank;
/*---------------------------------------*/ 
/* portfolio characteristics */

 proc means data=uvport noprint;
  by vvrank;
  output out=uv1 mean(vret fskew age lsize v medret)=vret fskew age lsize v medret std(vret)=stdv skewness(vret)=pskew median(vret)=median;
 
 proc print data=uv1; title'Characteristics of unconditional V portfolios';
 
/*---------------------------------------*/ 

proc sort data=uvport; by dt;
data uvport;
 merge uvport FF;
 by dt; 
 if vret=. then delete;
 vret=vret-rf;

proc sort data=uvport; by vvrank;

proc reg noprint data=uvport outest=models rsquare tableout;
model vret = mkt; by vvrank;
model vret = mkt smb hml; by vvrank;

/*-------------*/
data capm;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL1';
 keep vvrank _type_ intercept;

proc print data=capm; title'CAPM alphas of unconditional v portfolios';
/*-------------*/
data FFalpha;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL2';
 keep vvrank _type_ intercept;

proc print data=FFalpha; title'FF alphas of unconditional v portfolios';
/*------------------------------------------*/

/* create 1-5 portfolio */ 
data d0;
 set uvport;
 if vvrank=0;
 vret0=vret;
 keep dt vret0; 
 proc sort; by dt;
 
data d4;
 set uvport;
 if vvrank=4;
 vret4=vret;
 keep dt vret4;
 proc sort; by dt;
 
data ud5;
 merge d0 d4;
 by dt;
 uvret=vret0-vret4;
 keep dt uvret;
 proc sort; by dt;
 
proc means data=ud5 noprint;
output out=tmp mean(uvret)=uvret t(uvret)=tstat;

proc print data=tmp; title'Mean of unconditional 1-5 portfolio';
 
 data d5;
  set d5;
  keep dt vret;
  
data ucmc;
 merge ud5 d5;
 by dt;
 ucmc=uvret-vret;
 proc sort; by dt; 
 
proc means data=ucmc noprint;
output out=tmp mean(ucmc)=vret t(ucmc)=tstat;

proc print data=tmp; title'Mean of ucmc 1-5 portfolio';
 
data ucmc;
 merge ucmc FF;
 by dt;
 if ucmc=. then delete;
     
proc reg noprint data=ucmc outest=models rsquare tableout;
model ucmc = mkt; 
model ucmc = mkt smb hml; 
model uvret = mkt; 
model uvret = mkt smb hml; 


/*-------------*/
data capm;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL1';
 keep _type_ intercept;

proc print data=capm; title'CAPM alpha of ucmc';
/*-------------*/
data FFalpha;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL2';
 keep _type_ intercept;

proc print data=FFalpha; title'FF alpha of ucmc';
 
/*-------------*/
data capm;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL3';
 keep _type_ intercept;

proc print data=capm; title 'CAPM alpha of 1-5 portfolio for unconditional v portfolios';
/*-------------*/
data FFalpha;
 set models;
 if _TYPE_='PARMS' or _TYPE_='T';
 if _model_='MODEL4';
 keep _type_ intercept;

proc print data=FFalpha; title'FF alpha of 1-5 portfolio for unconditional v portfolios';

run;


