#!/bin/zsh
set -eu

key_file="${0:A:h}/data/featured-editor.key"
if [[ ! -r "$key_file" ]]; then
    print -u2 "The featured recipe editor key is missing from this Mac."
    exit 1
fi

IFS= read -r featured_editor_key < "$key_file"
open "https://family-recipies.logansmith.me/#edit-featured=$featured_editor_key"
