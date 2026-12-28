CREATE TABLE IF NOT EXISTS family_favorites (
    recipe TEXT NOT NULL,
    voter TEXT NOT NULL,
    PRIMARY KEY (recipe, voter)
);
