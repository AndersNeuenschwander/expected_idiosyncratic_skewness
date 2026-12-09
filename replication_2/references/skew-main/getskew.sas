options linesize=175;
libname ddd '/data1/crspdata';
llibname sss '~/hskew/';


data dts;
	infile'crsp_dt.txt';
	input dt nm;
	
	
proc sql;
  create table tmp as
  select distinct permno
  from sss.getskew0;  
  quit;		
	
		
	
/* Use tmp to find min and max permno*/
/* Below I break up the data into permno chunks becasue of memory issues */
	
%macro runall;
     	
		%do i=100 %to 934;
				data t1;
						set sss.getskew0;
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
						data sss.final;
								set stmp;
						run;
				%end;
				
				%else %do;
						proc append base=sss.final data=stmp;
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