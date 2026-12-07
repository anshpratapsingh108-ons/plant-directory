#!/bin/bash
P="psql -h /tmp/pgs -p 5544 -U postgres -X -q"
$P -c "drop database if exists testdb" -c "create database testdb" >/dev/null 2>&1
$P -d testdb -v ON_ERROR_STOP=1 -f /home/claude/online/test/fake_supabase.sql >/dev/null 2>/tmp/fake.err || { echo FAKE FAILED; cat /tmp/fake.err; }
$P -d testdb -v ON_ERROR_STOP=1 -f /home/claude/online/supabase-setup.sql >/dev/null 2>/tmp/setup.err || { echo SETUP FAILED; grep -v NOTICE /tmp/setup.err; }
