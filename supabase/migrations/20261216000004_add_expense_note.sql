-- One optional plain-text note per expense (D22).
alter table expenses
  add column note text check (note is null or length(note) <= 500);
