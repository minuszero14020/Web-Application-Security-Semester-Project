-- Non-destructive migration for an existing Phase 2 database.
CREATE TABLE IF NOT EXISTS auth_sessions (
  jti VARCHAR(64) PRIMARY KEY,
  user_id INT NOT NULL,
  expires_at DATETIME NOT NULL,
  INDEX (expires_at),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS login_limits (
  bucket CHAR(64) CHARACTER SET ascii PRIMARY KEY,
  failures INT UNSIGNED NOT NULL DEFAULT 0,
  expires_at DATETIME NOT NULL,
  INDEX (expires_at)
) ENGINE=InnoDB;
