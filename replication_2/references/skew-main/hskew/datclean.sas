/* first crack at using longer data series */

options linesize=175;
libname ssd '~/hskew/';
libname aaa '/data/boyer/data/';
libname ddd '/data1/crspdata';

/*-------------------------*/
/* Clean Up Skewness Files */
/*-------------------------*/

/* permno _freq_ skew_6mo v_6mo skew_6mo_tot v_6mo_tot nm */ 
%MACRO loop(dat);
 proc sort data=ssd.&dat; by permno nm;
 
 data &dat;
 	set ssd.&dat;
 	if permno=lag(permno) and nm=lag(nm) then delete; 	
 
    
%MEND;

%loop(sdattmp);
%loop(y1dattmp);
%loop(y2dattmp);
%loop(y3dattmp);
%loop(y5dattmp);
%loop(y10dattmp);

%MACRO join(dat1,dat2,outp);
 
 data ssd.&outp;
 	set ssd.&dat1 &dat2;
    
%MEND;


%join(skew_6mo,sdattmp,skew_6mo);
%join(skew_1yr,y1dattmp,skew_1yr);
%join(skew_2yr,y2dattmp,skew_2yr);
%join(skew_3yr,y3dattmp,skew_3yr);
%join(skew_5yr,y5dattmp,skew_5yr);
%join(skew_10yr,y10dattmp,skew_10yr);


