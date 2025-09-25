function toggleDark(){
  const html = document.documentElement;
  if (html.classList.contains('dark')) {
    html.classList.remove('dark');
    localStorage.setItem('theme','light');
  } else {
    html.classList.add('dark');
    localStorage.setItem('theme','dark');
  }
}
(function initTheme(){
  const pref = localStorage.getItem('theme');
  if(pref==='dark'){ document.documentElement.classList.add('dark');}
})();
