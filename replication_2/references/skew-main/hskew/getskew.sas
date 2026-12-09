options linesize=175;
libname ddd '/data1/crspdata';
libname sss '/data6';

data dts;
	infile'~/data/crsp_dt.txt';
	input dt nm;
	
%macro runall;
     	
		%do i=100 %to 934;
				data t1;
						set sss.dat0;
						where int(permno/100) eq &i.;
				run;
						
				proc sql;
	
         	  create table minperm as
         	  select permno, min(nm) as minnm 
         	  from t1 
         	  group by permno;

            create table uperm as
            select a.permno,b.nm 
            from minperm as a, dts as b
            where a.minnm<=b.nm;  

						create table dat1 as
						select a.permno, a.nm, b.retex, b.mkt, b.smb, b.hml, b.ret
						from uperm as a, t1 as b
						where b.nm<=a.nm and b.nm>a.nm-60 and a.permno=b.permno;
				quit;

        proc sort data=dat1;
        	by permno nm;
				
				proc reg noprint data=dat1;
		  		  model retex = mkt smb hml;
			  	  by permno nm;
				    output out=tmpout r=rysm;          
				run;  


			proc means data=tmpout noprint;
 				by permno nm;
 				output out=stmp skewness(rysm)=skew std(rysm)=vol skewness(ret)=skew_tot std(ret)=vol_tot;


				%if &i. eq 100 %then %do;
						data ssd.final;
								set stmp;
						run;
				%end;
				
				%else %do;
						proc append base=ssd.final data=stmp;
				%end;
				
			 data tmp;
			     	iter=&i.;
						d = datetime();
				  	put d=datetime16.;
			 run;
			 
			 proc print data=tmp; format d datetime16.;
			 quit;
		%end;

%mend;

%runall;

endsas;		




/*
 	 data &dat;
    set &dat stmp;
  	if _freq_<&strim then delete;
    if permno=. then delete;
    if use=0 then delete;
    keep nm permno &lab &vlab &lab_tot &vlab_tot _freq_;
    
    
    data tmp;
    	ff=&lab;
    	iter=&anchor;
			d = datetime();
		put d=datetime16.;
		run;
    	proc print;
*/

/*
proc sql;
  create table dat1 as
  select a.*, b.nm 
  from dat0 as a, crspdt as b
  where a.yyyymm=b.yyyymm;  
  quit;	
  
proc datasets nolist;
delete dat0;


proc sql;
  create table stmp as
  select mean(ret) as sk, std(ret) as stdv 
  from dat1 
  where nm>=426 and nm<=526
  group by permno;
  quit;	 

proc print data=stmp;
		
data tmp;
	set dat1;
	where nm>=426 and nm<=526;

proc sql;
  create table stmp2 as
  select mean(ret) as sk, std(ret) as stdv 
  from tmp 
  group by permno;
  quit;	 
		
proc print data=stmp2;	
endsas;
*/	

/*--------------------*/


 
/*
data ssd.FFloadings;
 set FFloadings;
 load_mkt=mkt;
 load_smb=smb;
 load_hml=hml;
 keep permno nm load_mkt load_smb load_hml; 
 proc means data=dat_res noprint;
 by permno nm;
 output out=vdat std(ry)=v skewness(ry)=skew skewness(ret)=tot_skew std(ret)=tot_v;
 
 data ssd.vdat;
  set vdat;
  if _freq_<17 then delete;
  keep permno nm v skew tot_skew tot_v;
  proc sort; by nm;
 */
/*--------------------------------*/ 
/* get idiosyncratic skewness*/

 
%MACRO loop(anchor);

 %MACRO sfreq(cut,strim,lab,vlab,lab_tot,vlab_tot,dat);

	 proc reg noprint data=dat2 outest=models rsquare;
    where nm<=&anchor and nm>=&anchor-&cut;
 	  model retex = mkt smb hml; by permno;
    output out=tmp r=rysm;           /* same as residual */

 /*
    data ssd.c1dat;
    	set tmp;
    	if _n_<100;
    	use=0;
     proc print;
      endsas;
*/
 
proc means data=tmp;

 /*

%LET DSID=%SYSFUNC(OPEN(tmp,IN));
%LET NOBS=%SYSFUNC(ATTRN(&DSID,NOBS));  
%LET RC=%SYSFUNC(CLOSE(&DSID)); 

data zzz;
	chk=&nobs;
	proc print;

endsas;

    data tmp;					
     set tmp;
     use=1;
  
    data tmp;
     set tmp ssd.c1dat;
     if permno=. then delete;
     nm=&anchor;
*/     
     proc sort; by permno use;

   proc means data=tmp noprint;
 			by permno;
 			where use=1;
 			output out=stmp skewness(rysm)=&lab std(rysm)=&vlab skewness(ret)=&lab_tot std(ret)=&vlab_tot mean(nm)=nm;

    proc datasets nolist;
    	append base=&dat data=stmp;

 	 data &dat;
    set &dat stmp;
  	if _freq_<&strim then delete;
    if permno=. then delete;
    if use=0 then delete;
    keep nm permno &lab &vlab &lab_tot &vlab_tot _freq_;
    
    
    data tmp;
    	ff=&lab;
    	iter=&anchor;
			d = datetime();
		put d=datetime16.;
		run;
    	proc print;
 %MEND;
	
	%sfreq(59,0,skew_5yr, v_5yr, skew_5yr_tot, v_5yr_tot, ssd.y5dattmp);	
/*
 %sfreq(5,80,skew_6mo, v_6mo, skew_6mo_tot, v_6mo_tot, ssd.sdattmp);		 
 %sfreq(11,160,skew_1yr, v_1yr, skew_1yr_tot, v_1yr_tot, ssd.y1dattmp);	
 %sfreq(23,320,skew_2yr, v_2yr, skew_2yr_tot, v_2yr_tot, ssd.y2dattmp);	
 %sfreq(35,480,skew_3yr, v_3yr, skew_3yr_tot, v_3yr_tot, ssd.y3dattmp);	
 %sfreq(59,800,skew_5yr, v_5yr, skew_5yr_tot, v_5yr_tot, ssd.y5dattmp);	
 %sfreq(119,1600,skew_10yr, v_10yr, skew_10yr_tot, v_10yr_tot, ssd.y10dattmp);	
*/
%MEND;

%macro doloop;
%do nn = 408 %to 1032;
/*%do nn = 969 %to 1020;*/
/*%do nn = 1021 %to 1032;*/
 %loop(&nn);
%end;
%mend;
%doloop;


data ssd.y5dattmp;
				 permno=.;
				 _type_=.;
				 _freq_=.;
				 skew_5yr=.;
				 v_5yr=.;
				 skew_5yr_tot=.;
				 v_5yr_tot=.;
				 nm=.;
		run;	