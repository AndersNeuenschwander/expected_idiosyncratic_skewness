options linesize=175;
libname ddd '/data1/crspdata';
llibname sss '~/hskew/';

data tmp;
set sss.final;
if nm>1200;
proc print; endsas;