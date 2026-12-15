-- create_st_fingerprint_simple.sql
CREATE TABLE IF NOT EXISTS sys_st_fingerprint (
    id INT NOT NULL AUTO_INCREMENT COMMENT '自增主键',
    card_no VARCHAR(10) NOT NULL COMMENT '职员ID',
    fingerprint_id INT NOT NULL COMMENT '指纹ID',
    feature BLOB NOT NULL COMMENT '指纹特征值',
    PRIMARY KEY (id),
    UNIQUE KEY uk_fingerprint_id (fingerprint_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='指纹特征表';