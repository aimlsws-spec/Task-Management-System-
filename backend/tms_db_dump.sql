-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: localhost    Database: tms_test
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `activity_logs`
--

DROP TABLE IF EXISTS `activity_logs`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `activity_logs` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `actor_user_id` bigint DEFAULT NULL,
  `action` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `entity_type` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `entity_id` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `task_id` bigint DEFAULT NULL,
  `before_json` json DEFAULT NULL,
  `after_json` json DEFAULT NULL,
  `ip` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `user_agent` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `request_id` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `ix_al_action` (`action`,`created_at`),
  KEY `ix_al_actor` (`actor_user_id`,`created_at`),
  KEY `ix_al_entity` (`entity_type`,`entity_id`,`created_at`),
  KEY `ix_al_task` (`task_id`,`created_at`),
  KEY `ix_activity_logs_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `activity_logs`
--

LOCK TABLES `activity_logs` WRITE;
/*!40000 ALTER TABLE `activity_logs` DISABLE KEYS */;
/*!40000 ALTER TABLE `activity_logs` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `alembic_version`
--

DROP TABLE IF EXISTS `alembic_version`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `alembic_version` (
  `version_num` varchar(32) COLLATE utf8mb4_unicode_ci NOT NULL,
  KEY `ix_alembic_version_key` (`version_num`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `alembic_version`
--

LOCK TABLES `alembic_version` WRITE;
/*!40000 ALTER TABLE `alembic_version` DISABLE KEYS */;
INSERT INTO `alembic_version` VALUES ('0032');
/*!40000 ALTER TABLE `alembic_version` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `comment_mentions`
--

DROP TABLE IF EXISTS `comment_mentions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `comment_mentions` (
  `comment_id` bigint DEFAULT NULL,
  `user_id` bigint DEFAULT NULL,
  KEY `user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `comment_mentions`
--

LOCK TABLES `comment_mentions` WRITE;
/*!40000 ALTER TABLE `comment_mentions` DISABLE KEYS */;
/*!40000 ALTER TABLE `comment_mentions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `companies`
--

DROP TABLE IF EXISTS `companies`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `companies` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `code` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `logo_url` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `founder_id` bigint DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT '1',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY `code` (`code`),
  KEY `fk_company_founder` (`founder_id`),
  KEY `ix_companies_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `companies`
--

LOCK TABLES `companies` WRITE;
/*!40000 ALTER TABLE `companies` DISABLE KEYS */;
/*!40000 ALTER TABLE `companies` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `company_ceos`
--

DROP TABLE IF EXISTS `company_ceos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `company_ceos` (
  `company_id` bigint DEFAULT NULL,
  `user_id` bigint DEFAULT NULL,
  `granted_by_user_id` bigint DEFAULT NULL,
  `granted_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY `fk_cceo_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `company_ceos`
--

LOCK TABLES `company_ceos` WRITE;
/*!40000 ALTER TABLE `company_ceos` DISABLE KEYS */;
/*!40000 ALTER TABLE `company_ceos` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `company_knowledge`
--

DROP TABLE IF EXISTS `company_knowledge`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `company_knowledge` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `company_id` bigint DEFAULT NULL,
  `entity_key` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `entity_name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `entity_type` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'product',
  `description` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `tech_stack` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `default_notes` text COLLATE utf8mb4_unicode_ci,
  `created_by_user_id` bigint DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY `uq_company_entity` (`company_id`,`entity_key`),
  KEY `ix_comp_knowledge_comp` (`company_id`),
  KEY `fk_comp_knowledge_user` (`created_by_user_id`),
  KEY `ix_company_knowledge_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `company_knowledge`
--

LOCK TABLES `company_knowledge` WRITE;
/*!40000 ALTER TABLE `company_knowledge` DISABLE KEYS */;
/*!40000 ALTER TABLE `company_knowledge` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `company_logos`
--

DROP TABLE IF EXISTS `company_logos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `company_logos` (
  `filename` varchar(120) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `content_type` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `data` longblob,
  `created_at` datetime DEFAULT NULL,
  KEY `ix_company_logos_filename` (`filename`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `company_logos`
--

LOCK TABLES `company_logos` WRITE;
/*!40000 ALTER TABLE `company_logos` DISABLE KEYS */;
/*!40000 ALTER TABLE `company_logos` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `deadline_extension_requests`
--

DROP TABLE IF EXISTS `deadline_extension_requests`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `deadline_extension_requests` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `requested_by_user_id` bigint DEFAULT NULL,
  `deadline_version` int DEFAULT NULL,
  `requested_due_at` datetime(6) DEFAULT NULL,
  `reason` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `status` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `decided_by_user_id` bigint DEFAULT NULL,
  `decided_at` datetime(6) DEFAULT NULL,
  `decision_note` text COLLATE utf8mb4_unicode_ci,
  `approved_due_at` datetime(6) DEFAULT NULL,
  `deadline_history_id` bigint DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `deadline_history_id` (`deadline_history_id`),
  KEY `decided_by_user_id` (`decided_by_user_id`),
  KEY `requested_by_user_id` (`requested_by_user_id`),
  KEY `ix_er_task` (`task_id`,`status`),
  KEY `ix_deadline_extension_requests_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `deadline_extension_requests`
--

LOCK TABLES `deadline_extension_requests` WRITE;
/*!40000 ALTER TABLE `deadline_extension_requests` DISABLE KEYS */;
/*!40000 ALTER TABLE `deadline_extension_requests` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `department_companies`
--

DROP TABLE IF EXISTS `department_companies`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `department_companies` (
  `department_id` bigint DEFAULT NULL,
  `company_id` bigint DEFAULT NULL,
  KEY `fk_dept_comp_comp` (`company_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `department_companies`
--

LOCK TABLES `department_companies` WRITE;
/*!40000 ALTER TABLE `department_companies` DISABLE KEYS */;
/*!40000 ALTER TABLE `department_companies` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `department_heads`
--

DROP TABLE IF EXISTS `department_heads`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `department_heads` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `department_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `role` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'head',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY `uq_dept_emp_role` (`department_id`,`employee_id`,`role`),
  KEY `fk_dept_head_emp` (`employee_id`),
  KEY `ix_department_heads_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `department_heads`
--

LOCK TABLES `department_heads` WRITE;
/*!40000 ALTER TABLE `department_heads` DISABLE KEYS */;
/*!40000 ALTER TABLE `department_heads` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `department_reminders`
--

DROP TABLE IF EXISTS `department_reminders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `department_reminders` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `company_id` bigint DEFAULT '1',
  `department_id` bigint DEFAULT NULL,
  `category` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `custom_category` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `title` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `amount` decimal(12,2) DEFAULT NULL,
  `target_date` date DEFAULT NULL,
  `target_time` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT '09:00',
  `recurrence` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'none',
  `advance_notice_days` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT '[0]',
  `target_employee_id` bigint DEFAULT NULL,
  `last_fired_date` date DEFAULT NULL,
  `next_due_date` date DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT '1',
  `created_by_user_id` bigint DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY `ix_dept_rem_dept` (`department_id`),
  KEY `ix_dept_rem_company` (`company_id`),
  KEY `ix_dept_rem_due` (`next_due_date`,`is_active`),
  KEY `fk_dept_rem_emp` (`target_employee_id`),
  KEY `fk_dept_rem_creator` (`created_by_user_id`),
  KEY `ix_department_reminders_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `department_reminders`
--

LOCK TABLES `department_reminders` WRITE;
/*!40000 ALTER TABLE `department_reminders` DISABLE KEYS */;
/*!40000 ALTER TABLE `department_reminders` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `departments`
--

DROP TABLE IF EXISTS `departments`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `departments` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `code` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `parent_id` bigint DEFAULT NULL,
  `head_employee_id` bigint DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `is_system` tinyint(1) DEFAULT '0',
  `self_service` tinyint(1) DEFAULT '1',
  `qa_employee_id` bigint DEFAULT NULL,
  `company_id` bigint DEFAULT NULL,
  `sub_head_employee_id` bigint DEFAULT NULL,
  UNIQUE KEY `code` (`code`),
  UNIQUE KEY `name` (`name`),
  KEY `parent_id` (`parent_id`),
  KEY `fk_dept_head` (`head_employee_id`),
  KEY `fk_dept_qa` (`qa_employee_id`),
  KEY `fk_dept_company` (`company_id`),
  KEY `fk_dept_subhead` (`sub_head_employee_id`),
  KEY `ix_departments_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `departments`
--

LOCK TABLES `departments` WRITE;
/*!40000 ALTER TABLE `departments` DISABLE KEYS */;
INSERT INTO `departments` VALUES (1,'Management','MGMT',NULL,NULL,1,'2026-12-02 10:16:46.167127',1,0,NULL,NULL,NULL),(2,'Unassigned','UNASSIGNED',NULL,NULL,1,'2026-12-02 10:16:46.167127',1,0,NULL,NULL,NULL);
/*!40000 ALTER TABLE `departments` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `email_logs`
--

DROP TABLE IF EXISTS `email_logs`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `email_logs` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `notification_id` bigint DEFAULT NULL,
  `to_user_id` bigint DEFAULT NULL,
  `to_email` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `subject` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `body_text` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `body_html` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `urgent` tinyint(1) DEFAULT NULL,
  `status` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `attempts` int DEFAULT NULL,
  `next_attempt_at` datetime(6) DEFAULT NULL,
  `last_error` text COLLATE utf8mb4_unicode_ci,
  `backend` varchar(10) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `sent_at` datetime(6) DEFAULT NULL,
  KEY `notification_id` (`notification_id`),
  KEY `to_user_id` (`to_user_id`),
  KEY `ix_email_status` (`status`,`next_attempt_at`),
  KEY `ix_email_logs_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `email_logs`
--

LOCK TABLES `email_logs` WRITE;
/*!40000 ALTER TABLE `email_logs` DISABLE KEYS */;
/*!40000 ALTER TABLE `email_logs` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `employee_companies`
--

DROP TABLE IF EXISTS `employee_companies`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `employee_companies` (
  `employee_id` bigint DEFAULT NULL,
  `company_id` bigint DEFAULT NULL,
  KEY `fk_emp_comp_comp` (`company_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `employee_companies`
--

LOCK TABLES `employee_companies` WRITE;
/*!40000 ALTER TABLE `employee_companies` DISABLE KEYS */;
/*!40000 ALTER TABLE `employee_companies` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `employee_leaves`
--

DROP TABLE IF EXISTS `employee_leaves`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `employee_leaves` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `employee_id` bigint DEFAULT NULL,
  `from_date` date DEFAULT NULL,
  `to_date` date DEFAULT NULL,
  `type` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  KEY `ix_leave_emp` (`employee_id`,`from_date`,`to_date`),
  KEY `ix_employee_leaves_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `employee_leaves`
--

LOCK TABLES `employee_leaves` WRITE;
/*!40000 ALTER TABLE `employee_leaves` DISABLE KEYS */;
/*!40000 ALTER TABLE `employee_leaves` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `employees`
--

DROP TABLE IF EXISTS `employees`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `employees` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint DEFAULT NULL,
  `employee_code` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `full_name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `phone` varchar(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `job_title` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `department_id` bigint DEFAULT NULL,
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `joined_on` date DEFAULT NULL,
  `date_of_birth` date DEFAULT NULL,
  `left_on` date DEFAULT NULL,
  `daily_capacity_hours` decimal(4,2) DEFAULT NULL,
  `can_receive_tasks` tinyint(1) DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `company_id` bigint DEFAULT NULL,
  `missed_deadline_count` int DEFAULT '0',
  UNIQUE KEY `employee_code` (`employee_code`),
  UNIQUE KEY `user_id` (`user_id`),
  KEY `ix_emp_dept_status` (`department_id`,`status`),
  KEY `fk_emp_company` (`company_id`),
  KEY `ix_employees_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `employees`
--

LOCK TABLES `employees` WRITE;
/*!40000 ALTER TABLE `employees` DISABLE KEYS */;
/*!40000 ALTER TABLE `employees` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `holidays`
--

DROP TABLE IF EXISTS `holidays`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `holidays` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `date` date DEFAULT NULL,
  `name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_working_override` tinyint(1) DEFAULT NULL,
  UNIQUE KEY `date` (`date`),
  KEY `ix_holidays_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `holidays`
--

LOCK TABLES `holidays` WRITE;
/*!40000 ALTER TABLE `holidays` DISABLE KEYS */;
/*!40000 ALTER TABLE `holidays` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `job_failures`
--

DROP TABLE IF EXISTS `job_failures`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `job_failures` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `job` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `error` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `context` json DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `ix_job_failures_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `job_failures`
--

LOCK TABLES `job_failures` WRITE;
/*!40000 ALTER TABLE `job_failures` DISABLE KEYS */;
/*!40000 ALTER TABLE `job_failures` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `login_otps`
--

DROP TABLE IF EXISTS `login_otps`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `login_otps` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint DEFAULT NULL,
  `challenge_hash` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `code_hash` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `purpose` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'login',
  `expires_at` datetime DEFAULT NULL,
  `attempts` int DEFAULT '0',
  `sends` int DEFAULT '1',
  `last_sent_at` datetime DEFAULT NULL,
  `used_at` datetime DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  UNIQUE KEY `challenge_hash` (`challenge_hash`),
  KEY `ix_login_otps_user_id` (`user_id`),
  KEY `ix_login_otps_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `login_otps`
--

LOCK TABLES `login_otps` WRITE;
/*!40000 ALTER TABLE `login_otps` DISABLE KEYS */;
/*!40000 ALTER TABLE `login_otps` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `manager_departments`
--

DROP TABLE IF EXISTS `manager_departments`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `manager_departments` (
  `employee_id` bigint DEFAULT NULL,
  `department_id` bigint DEFAULT NULL,
  KEY `department_id` (`department_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `manager_departments`
--

LOCK TABLES `manager_departments` WRITE;
/*!40000 ALTER TABLE `manager_departments` DISABLE KEYS */;
/*!40000 ALTER TABLE `manager_departments` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `notification_preferences`
--

DROP TABLE IF EXISTS `notification_preferences`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `notification_preferences` (
  `user_id` bigint DEFAULT NULL,
  `event_type` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `channel` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `enabled` tinyint(1) DEFAULT NULL,
  KEY `ix_notification_preferences_key` (`user_id`,`event_type`,`channel`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `notification_preferences`
--

LOCK TABLES `notification_preferences` WRITE;
/*!40000 ALTER TABLE `notification_preferences` DISABLE KEYS */;
/*!40000 ALTER TABLE `notification_preferences` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `notification_rules`
--

DROP TABLE IF EXISTS `notification_rules`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `notification_rules` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `event_type` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `selector` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `channels` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `mandatory` tinyint(1) DEFAULT NULL,
  `urgent` tinyint(1) DEFAULT NULL,
  `enabled` tinyint(1) DEFAULT NULL,
  `condition_json` json DEFAULT NULL,
  `note` varchar(200) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  KEY `ix_nr_event` (`event_type`,`enabled`),
  KEY `ix_notification_rules_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=195 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `notification_rules`
--

LOCK TABLES `notification_rules` WRITE;
/*!40000 ALTER TABLE `notification_rules` DISABLE KEYS */;
INSERT INTO `notification_rules` VALUES (1,'TASK_CREATED','ASSIGNEE','in_app,email',1,0,1,'null',NULL),(2,'TASK_CREATED','DIRECT_MANAGER','in_app,email',0,0,1,'null',NULL),(3,'TASK_CREATED','DEPARTMENT_HEAD','in_app,email',0,0,1,'null',NULL),(4,'TASK_CREATED','ANCESTOR_ROLE:manager','in_app,email',0,0,1,'null',NULL),(5,'TASK_CREATED','ROLE:ceo','in_app,email',0,0,1,'{\"assigner_role\": [\"owner\"]}',NULL),(6,'TASK_CREATED','ROLE:ceo','in_app',0,0,0,'{\"assigner_role\": [\"manager\", \"department_head\"]}',NULL),(7,'TASK_CREATED','ROLE:owner','in_app',0,0,0,'{\"assigner_role\": [\"manager\", \"department_head\", \"ceo\"]}',NULL),(8,'TASK_CREATED','ACTOR','in_app',0,0,0,'null',NULL),(9,'TASK_CREATED','ROLE:ceo','in_app,email',0,0,1,'{\"assignee_role\": [\"ceo\", \"department_head\", \"sub_head\"], \"assigner_role\": [\"ceo\", \"department_head\", \"sub_head\"]}',NULL),(10,'TASK_CREATED','ROLE:manager','in_app',0,0,1,'{\"assignee_role\": [\"ceo\", \"department_head\", \"sub_head\"], \"assigner_role\": [\"ceo\", \"department_head\", \"sub_head\"]}',NULL),(11,'TASK_CREATED','ROLE:owner','in_app',0,0,1,'{\"assignee_role\": [\"ceo\", \"department_head\", \"sub_head\"], \"assigner_role\": [\"ceo\", \"department_head\", \"sub_head\"]}',NULL),(12,'PROJECT_HEAD_NAMED','TARGET_USER','in_app,email',1,0,1,'null',NULL),(13,'PROJECT_MEMBER_ADDED','TARGET_USER','in_app,email',0,0,1,'null',NULL),(14,'PROJECT_CREATED','ROLE:ceo','in_app,email',0,0,1,'null',NULL),(15,'PROJECT_CREATED','ROLE:owner','in_app,email',0,0,1,'null',NULL),(16,'PROJECT_DEADLINE_NEEDED','TARGET_USERS','in_app,email',1,1,1,'null',NULL),(17,'PROJECT_DEADLINE_SET','ROLE:ceo','in_app,email',0,0,1,'null',NULL),(18,'PROJECT_DEADLINE_SET','ROLE:owner','in_app,email',0,0,1,'null',NULL),(19,'TASK_DEADLINE_NEEDED','TARGET_USERS','in_app,email',1,1,1,'null',NULL),(20,'TASK_DEADLINE_SET','ASSIGNER','in_app,email',0,0,1,'null',NULL),(21,'TASK_DEADLINE_SET','ROLE:ceo','in_app,email',0,0,1,'null',NULL),(22,'TASK_DEADLINE_SET','ROLE:owner','in_app,email',0,0,1,'null',NULL),(23,'PROJECT_DEADLINE_TOMORROW','PROJECT_PEOPLE','in_app,email',1,0,1,'null',NULL),(24,'PROJECT_DEADLINE_TODAY','PROJECT_PEOPLE','in_app,email',1,1,1,'null',NULL),(25,'PROJECT_DEADLINE_3H','PROJECT_PEOPLE','in_app,email',1,1,1,'null',NULL),(26,'PROJECT_OVERDUE','PROJECT_PEOPLE','in_app,email',1,1,1,'null',NULL),(27,'PROJECT_OVERDUE','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(28,'PROJECT_OVERDUE','ROLE:owner','in_app,email',1,1,1,'null',NULL),(29,'PROJECT_TASK_ASSIGNED','PROJECT_HEAD','in_app,email',1,0,1,'null',NULL),(30,'TASK_HEAD_REVIEW_NEEDED','PROJECT_HEAD','in_app,email',1,1,1,'null',NULL),(31,'TASK_HEAD_APPROVED','ASSIGNEE','in_app',0,0,1,'null',NULL),(32,'PROJECT_QA_NAMED','TARGET_USER','in_app,email',1,0,1,'null',NULL),(33,'TASK_QA_ASSIGNED','TASK_QA','in_app,email',1,0,1,'null',NULL),(34,'TASK_QA_REVIEW_NEEDED','TASK_QA','in_app,email',1,1,1,'null',NULL),(35,'TASK_CREATED','TASK_LOOP','in_app,email',0,0,1,'null',NULL),(36,'TASK_QA_APPROVED','ASSIGNEE','in_app',0,0,1,'null',NULL),(37,'TASK_QA_APPROVED','TASK_LOOP','in_app',0,0,1,'null',NULL),(38,'TASK_REVIEW_REJECTED','TASK_LOOP','in_app,email',0,0,1,'null',NULL),(39,'TASK_REVIEW_APPROVED','TASK_LOOP','in_app,email',0,0,1,'null',NULL),(40,'TASK_SUBMITTED','TASK_LOOP','in_app',0,0,1,'null',NULL),(41,'TASK_LEADERSHIP_REVIEW_NEEDED','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(42,'TASK_LEADERSHIP_REVIEW_NEEDED','ROLE:owner','in_app,email',1,1,1,'null',NULL),(43,'PROJECT_READY_FOR_REVIEW','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(44,'PROJECT_READY_FOR_REVIEW','ROLE:owner','in_app,email',1,1,1,'null',NULL),(45,'PROJECT_COMPLETED','PROJECT_HEAD','in_app,email',0,0,1,'null',NULL),(46,'PROJECT_COMPLETED','PROJECT_MEMBERS','in_app',0,0,1,'null',NULL),(47,'EMPLOYEE_SIGNED_UP','ROLE:owner','in_app,email',1,0,1,'null',NULL),(48,'EMPLOYEE_SIGNED_UP','ROLE:admin','in_app,email',1,0,1,'null',NULL),(49,'EMPLOYEE_JOIN_REQUEST','ROLE:owner','in_app,email',1,1,1,'null',NULL),(50,'EMPLOYEE_JOIN_REQUEST','ROLE:admin','in_app,email',1,1,1,'null',NULL),(51,'EMPLOYEE_JOIN_REQUEST','COMPANY_CEO','in_app,email',1,1,1,'null',NULL),(52,'TASK_OWNERSHIP_TAKEN','ASSIGNEE','in_app',0,0,1,'null',NULL),(53,'TASK_OWNERSHIP_TAKEN','ASSIGNER','in_app',0,0,1,'null',NULL),(54,'TASK_OWNERSHIP_TAKEN','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(55,'TASK_OWNERSHIP_TAKEN','ANCESTOR_ROLE:manager','in_app',0,0,1,'null',NULL),(56,'TASK_REASSIGNED','ASSIGNEE','in_app,email',1,0,1,'null',NULL),(57,'TASK_REASSIGNED','PREVIOUS_ASSIGNEE','in_app',1,0,1,'null',NULL),(58,'TASK_REASSIGNED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(59,'TASK_REASSIGNED','DEPARTMENT_HEAD','in_app',0,0,1,'null',NULL),(60,'TASK_REASSIGNED','ROLE:manager','in_app',0,0,1,'null',NULL),(61,'TASK_REASSIGNED','ROLE:ceo','in_app',0,0,1,'null',NULL),(62,'TASK_REASSIGNED','ROLE:owner','in_app',0,0,1,'null',NULL),(63,'TASK_ACKNOWLEDGED','ASSIGNER','in_app',0,0,1,'null',NULL),(64,'TASK_ACKNOWLEDGED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(65,'TASK_ACKNOWLEDGED','ROLE:ceo','in_app',0,0,0,'null',NULL),(66,'TASK_ACKNOWLEDGED','ROLE:owner','in_app',0,0,0,'null',NULL),(67,'TASK_STARTED','ASSIGNER','in_app',0,0,1,'null',NULL),(68,'TASK_STARTED','DIRECT_MANAGER','in_app',0,0,0,'null',NULL),(69,'TASK_PROGRESS','ASSIGNER','in_app',0,0,1,'null',NULL),(70,'TASK_PROGRESS','DIRECT_MANAGER','in_app',0,0,0,'null',NULL),(71,'TASK_PRIORITY_CHANGED','ASSIGNEE','in_app,email',1,0,1,'null',NULL),(72,'TASK_PRIORITY_CHANGED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(73,'TASK_ON_HOLD','ASSIGNEE','in_app',0,0,1,'null',NULL),(74,'TASK_ON_HOLD','ASSIGNER','in_app',0,0,1,'null',NULL),(75,'TASK_RESUMED_FROM_HOLD','ASSIGNEE','in_app',0,0,1,'null',NULL),(76,'TASK_COMPLETED','ASSIGNER','in_app,email',0,0,1,'null',NULL),(77,'TASK_COMPLETED','DIRECT_MANAGER','in_app,email',0,0,1,'null',NULL),(78,'TASK_COMPLETED','DEPARTMENT_HEAD','in_app',0,0,1,'null',NULL),(79,'TASK_COMPLETED','ACTOR','in_app',0,0,1,'null',NULL),(80,'TASK_COMPLETED','ROLE:ceo','in_app',0,0,0,'null',NULL),(81,'TASK_COMPLETED','ROLE:owner','in_app',0,0,0,'null',NULL),(82,'TASK_SUBMITTED','DIRECT_MANAGER','in_app,email',0,0,1,'null',NULL),(83,'TASK_SUBMITTED','DEPARTMENT_HEAD','in_app,email',0,0,1,'null',NULL),(84,'TASK_SUBMITTED','ASSIGNER','in_app,email',0,0,1,'null',NULL),(85,'TASK_SUBMITTED','ACTOR','in_app',0,0,1,'null',NULL),(86,'TASK_REVIEW_APPROVED','ASSIGNEE','in_app,email',1,0,1,'null',NULL),(87,'TASK_REVIEW_REJECTED','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(88,'TASK_VERIFIED','ASSIGNEE','in_app',0,0,1,'null',NULL),(89,'TASK_REVERTED','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(90,'TASK_REVERTED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(91,'TASK_REVERTED','ASSIGNER','in_app',0,0,1,'null',NULL),(92,'TASK_CANCELLED','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(93,'TASK_CANCELLED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(94,'TASK_CANCELLED','ASSIGNER','in_app',0,0,1,'null',NULL),(95,'TASK_DEADLINE_CHANGED','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(96,'TASK_DEADLINE_CHANGED','ASSIGNER','in_app,email',1,1,1,'null',NULL),(97,'TASK_DEADLINE_CHANGED','TASK_LOOP','in_app,email',1,1,1,'null',NULL),(98,'TASK_DEADLINE_CHANGED','MANAGER_CHAIN','in_app,email',1,1,1,'null',NULL),(99,'TASK_DEADLINE_CHANGED','DEPARTMENT_HEAD','in_app,email',1,1,1,'null',NULL),(100,'TASK_DEADLINE_CHANGED','DEPARTMENT_SUBHEAD','in_app,email',1,1,1,'null',NULL),(101,'TASK_DEADLINE_CHANGED','TASK_QA','in_app,email',1,1,1,'null',NULL),(102,'TASK_DEADLINE_CHANGED','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(103,'TASK_DEADLINE_CHANGED','ROLE:owner','in_app,email',1,1,1,'null',NULL),(104,'DELAY_EXPLANATION_SUBMITTED','ACTOR','in_app',0,0,1,'null',NULL),(105,'DELAY_EXPLANATION_SUBMITTED','DIRECT_MANAGER','in_app,email',0,0,1,'null',NULL),(106,'DELAY_EXPLANATION_SUBMITTED','DEPARTMENT_HEAD','in_app,email',0,0,1,'null',NULL),(107,'DELAY_EXPLANATION_SUBMITTED','DEPARTMENT_SUBHEAD','in_app,email',0,0,1,'null',NULL),(108,'DELAY_EXPLANATION_SUBMITTED','ANCESTOR_ROLE:manager','in_app,email',0,0,1,'null',NULL),(109,'DELAY_RELEASED','ROLE:ceo','in_app,email',0,0,1,'null',NULL),(110,'DELAY_RELEASED','ROLE:owner','in_app,email',0,0,1,'null',NULL),(111,'DELAY_RELEASED','TASK_LOOP','in_app,email',0,0,1,'null',NULL),(112,'DELAY_RELEASED','ASSIGNER','in_app',0,0,1,'null',NULL),(113,'EXTENSION_REQUESTED','DIRECT_MANAGER','in_app,email',0,0,1,'null',NULL),(114,'EXTENSION_REQUESTED','DEPARTMENT_HEAD','in_app,email',0,0,1,'null',NULL),(115,'EXTENSION_REQUESTED','ASSIGNER','in_app',0,0,1,'null',NULL),(116,'EXTENSION_REQUESTED','ANCESTOR_ROLE:manager','in_app',0,0,1,'null',NULL),(117,'EXTENSION_REQUESTED','ACTOR','in_app',0,0,1,'null',NULL),(118,'EXTENSION_DECIDED','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(119,'DELAY_EXPLANATION_SUBMITTED','ASSIGNER','in_app',0,0,1,'{\"assigner_role\": [\"manager\", \"department_head\"]}',NULL),(120,'DELAY_REVIEWED','ASSIGNEE','in_app,email',1,0,1,'null',NULL),(121,'TASK_REMINDER_24H','ASSIGNEE','in_app,email',1,0,1,'null',NULL),(122,'TASK_REMINDER_3H','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(123,'TASK_REMINDER_2H','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(124,'TASK_OVERDUE','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(125,'TASK_OVERDUE','DIRECT_MANAGER','in_app,email',1,1,1,'null',NULL),(126,'TASK_OVERDUE','DEPARTMENT_HEAD','in_app,email',1,1,1,'null',NULL),(127,'TASK_OVERDUE','ANCESTOR_ROLE:manager','in_app,email',1,1,1,'null',NULL),(128,'TASK_OVERDUE','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(129,'TASK_OVERDUE','ROLE:owner','in_app,email',1,1,1,'null',NULL),(130,'TASK_ESCALATION_1','ASSIGNEE','in_app,email',1,1,1,'null',NULL),(131,'TASK_ESCALATION_2','DIRECT_MANAGER','in_app,email',1,1,1,'null',NULL),(132,'TASK_ESCALATION_2','DEPARTMENT_HEAD','in_app,email',1,1,1,'null',NULL),(133,'TASK_ESCALATION_2','ANCESTOR_ROLE:manager','in_app,email',1,1,1,'null',NULL),(134,'TASK_ESCALATION_2','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(135,'TASK_ESCALATION_2','ASSIGNEE','in_app',1,0,1,'null',NULL),(136,'TASK_ESCALATION_3','DIRECT_MANAGER','in_app,email',1,1,1,'null',NULL),(137,'TASK_ESCALATION_3','DEPARTMENT_HEAD','in_app,email',1,1,1,'null',NULL),(138,'TASK_ESCALATION_3','ANCESTOR_ROLE:manager','in_app,email',1,1,1,'null',NULL),(139,'TASK_ESCALATION_3','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(140,'TASK_ESCALATION_3','ROLE:owner','in_app,email',1,1,1,'null',NULL),(141,'TASK_ESCALATION_3','ASSIGNEE','in_app',1,0,1,'null',NULL),(142,'TIMER_CHECKIN','ASSIGNEE','in_app',1,0,1,'null',NULL),(143,'TIMER_AUTO_CLOSED','ASSIGNEE','in_app,email',1,0,1,'null',NULL),(144,'TIME_CORRECTION_REQUESTED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(145,'TIME_CORRECTION_REQUESTED','DEPARTMENT_HEAD','in_app',0,0,1,'null',NULL),(146,'TIME_CORRECTION_REQUESTED','ANCESTOR_ROLE:manager','in_app',0,0,1,'null',NULL),(147,'TIME_CORRECTION_APPROVED','ASSIGNEE','in_app',1,0,1,'null',NULL),(148,'TIME_CORRECTION_REJECTED','ASSIGNEE','in_app',1,0,1,'null',NULL),(149,'TIME_LOG_ADJUSTED','ASSIGNEE','in_app',0,0,1,'null',NULL),(150,'TIME_UNCONFIRMED_3D','DIRECT_MANAGER','in_app,email',0,0,1,'null',NULL),(151,'TIME_UNCONFIRMED_3D','DEPARTMENT_HEAD','in_app',0,0,1,'null',NULL),(152,'BLOCKER_RAISED','ACTOR','in_app',0,0,1,'null',NULL),(153,'BLOCKER_RAISED','DIRECT_MANAGER','in_app,email',0,1,1,'null',NULL),(154,'BLOCKER_RAISED','DEPARTMENT_HEAD','in_app,email',0,1,1,'null',NULL),(155,'BLOCKER_RAISED','ANCESTOR_ROLE:manager','in_app,email',0,1,1,'null',NULL),(156,'BLOCKER_RAISED','ASSIGNER','in_app',0,0,1,'null',NULL),(157,'BLOCKER_RAISED','ROLE:ceo','in_app,email',0,1,1,'{\"priority\": [\"critical\"]}',NULL),(158,'BLOCKER_RAISED','ROLE:owner','in_app,email',0,1,1,'{\"priority\": [\"critical\"]}',NULL),(159,'BLOCKER_ACKNOWLEDGED','BLOCKER_RAISER','in_app',1,0,1,'null',NULL),(160,'BLOCKER_ASSIGNED','BLOCKER_OWNER','in_app,email',1,0,1,'null',NULL),(161,'BLOCKER_ASSIGNED','BLOCKER_RAISER','in_app',0,0,1,'null',NULL),(162,'BLOCKER_IN_PROGRESS','BLOCKER_RAISER','in_app',0,0,1,'null',NULL),(163,'BLOCKER_REPLIED','BLOCKER_RAISER','in_app,email',0,0,1,'null',NULL),(164,'BLOCKER_REPLIED','BLOCKER_OWNER','in_app',0,0,1,'null',NULL),(165,'BLOCKER_REPLIED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(166,'BLOCKER_RESOLVED','BLOCKER_RAISER','in_app,email',1,0,1,'null',NULL),(167,'BLOCKER_RESOLVED','DIRECT_MANAGER','in_app,email',0,0,1,'null',NULL),(168,'BLOCKER_RESOLVED','ASSIGNER','in_app',0,0,1,'null',NULL),(169,'BLOCKER_RESOLVED','ROLE:ceo','in_app',0,0,0,'null',NULL),(170,'BLOCKER_RESOLVED','ROLE:owner','in_app',0,0,0,'null',NULL),(171,'BLOCKER_CLOSED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(172,'BLOCKER_CLOSED','BLOCKER_OWNER','in_app',0,0,1,'null',NULL),(173,'BLOCKER_REOPENED','DIRECT_MANAGER','in_app,email',0,1,1,'null',NULL),(174,'BLOCKER_REOPENED','DEPARTMENT_HEAD','in_app,email',0,1,1,'null',NULL),(175,'BLOCKER_REOPENED','BLOCKER_OWNER','in_app',0,0,1,'null',NULL),(176,'BLOCKER_ESCALATED','DEPARTMENT_HEAD','in_app,email',1,1,1,'null',NULL),(177,'BLOCKER_ESCALATED','ANCESTOR_ROLE:manager','in_app,email',1,1,1,'null',NULL),(178,'BLOCKER_ESCALATED','ROLE:ceo','in_app,email',1,1,1,'null',NULL),(179,'BLOCKER_ESCALATED','ROLE:owner','in_app,email',1,1,1,'null',NULL),(180,'BLOCKER_ESCALATED','BLOCKER_RAISER','in_app',0,0,1,'null',NULL),(181,'COMMENT_ADDED','MENTIONED','in_app,email',0,0,1,'null',NULL),(182,'COMMENT_ADDED','COMMENT_PARENT_AUTHOR','in_app',0,0,1,'null',NULL),(183,'COMMENT_ADDED','ASSIGNEE','in_app',0,0,1,'null',NULL),(184,'COMMENT_ADDED','ASSIGNER','in_app',0,0,1,'null',NULL),(185,'COMMENT_ADDED','TASK_LOOP','in_app,email',1,0,1,'null',NULL),(186,'QUESTION_ASKED','TASK_LOOP','in_app,email',1,0,1,'null',NULL),(187,'BLOCKER_RAISED','TASK_LOOP','in_app,email',0,0,1,'null',NULL),(188,'BLOCKER_REPLIED','TASK_LOOP','in_app,email',0,0,1,'null',NULL),(189,'BLOCKER_RESOLVED','TASK_LOOP','in_app,email',0,0,1,'null',NULL),(190,'QUESTION_ASKED','MENTIONED','in_app,email',0,0,1,'null',NULL),(191,'QUESTION_ASKED','ASSIGNER','in_app,email',0,0,1,'null',NULL),(192,'QUESTION_ASKED','DIRECT_MANAGER','in_app',0,0,1,'null',NULL),(193,'QUESTION_ASKED','DEPARTMENT_HEAD','in_app',0,0,1,'null',NULL),(194,'QUESTION_ASKED','ASSIGNEE','in_app',0,0,1,'null',NULL);
/*!40000 ALTER TABLE `notification_rules` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `notifications`
--

DROP TABLE IF EXISTS `notifications`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `notifications` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint DEFAULT NULL,
  `event_type` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `title` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `body` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `task_id` bigint DEFAULT NULL,
  `reasons` json DEFAULT NULL,
  `dedupe_key` varchar(160) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `urgent` tinyint(1) DEFAULT NULL,
  `is_read` tinyint(1) DEFAULT NULL,
  `read_at` datetime(6) DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `uq_notification_dedupe` (`user_id`,`dedupe_key`),
  KEY `ix_notif_user` (`user_id`,`is_read`,`created_at`),
  KEY `ix_notifications_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `notifications`
--

LOCK TABLES `notifications` WRITE;
/*!40000 ALTER TABLE `notifications` DISABLE KEYS */;
/*!40000 ALTER TABLE `notifications` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `org_positions`
--

DROP TABLE IF EXISTS `org_positions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `org_positions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `company_id` bigint DEFAULT NULL,
  `title` varchar(120) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `role_code` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'employee',
  `department_id` bigint DEFAULT NULL,
  `parent_position_id` bigint DEFAULT NULL,
  `reports_to_employee_id` bigint DEFAULT NULL,
  `assigned_employee_id` bigint DEFAULT NULL,
  `sort_order` int DEFAULT '0',
  `created_by` bigint DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  KEY `department_id` (`department_id`),
  KEY `parent_position_id` (`parent_position_id`),
  KEY `reports_to_employee_id` (`reports_to_employee_id`),
  KEY `assigned_employee_id` (`assigned_employee_id`),
  KEY `created_by` (`created_by`),
  KEY `ix_org_pos_company` (`company_id`),
  KEY `ix_org_positions_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `org_positions`
--

LOCK TABLES `org_positions` WRITE;
/*!40000 ALTER TABLE `org_positions` DISABLE KEYS */;
/*!40000 ALTER TABLE `org_positions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `outbox_events`
--

DROP TABLE IF EXISTS `outbox_events`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `outbox_events` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `event_type` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `task_id` bigint DEFAULT NULL,
  `actor_user_id` bigint DEFAULT NULL,
  `payload` json DEFAULT NULL,
  `dedupe_key` varchar(160) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `attempts` int DEFAULT NULL,
  `last_error` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  `processed_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `uq_outbox_dedupe` (`dedupe_key`),
  KEY `ix_outbox_status` (`status`,`id`),
  KEY `ix_outbox_events_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `outbox_events`
--

LOCK TABLES `outbox_events` WRITE;
/*!40000 ALTER TABLE `outbox_events` DISABLE KEYS */;
/*!40000 ALTER TABLE `outbox_events` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `password_reset_tokens`
--

DROP TABLE IF EXISTS `password_reset_tokens`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `password_reset_tokens` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint DEFAULT NULL,
  `token_hash` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `expires_at` datetime(6) DEFAULT NULL,
  `used_at` datetime(6) DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `token_hash` (`token_hash`),
  KEY `ix_password_reset_tokens_user_id` (`user_id`),
  KEY `ix_password_reset_tokens_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `password_reset_tokens`
--

LOCK TABLES `password_reset_tokens` WRITE;
/*!40000 ALTER TABLE `password_reset_tokens` DISABLE KEYS */;
/*!40000 ALTER TABLE `password_reset_tokens` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `permissions`
--

DROP TABLE IF EXISTS `permissions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `code` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `description` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `category` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  UNIQUE KEY `code` (`code`),
  KEY `ix_permissions_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=30 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `permissions`
--

LOCK TABLES `permissions` WRITE;
/*!40000 ALTER TABLE `permissions` DISABLE KEYS */;
INSERT INTO `permissions` VALUES (1,'task.view','View tasks','task'),(2,'task.create','Create tasks','task'),(3,'task.assign','Assign tasks to employees','task'),(4,'task.edit','Edit task fields','task'),(5,'task.reassign','Reassign tasks','task'),(6,'task.priority.change','Change priority','task'),(7,'task.deadline.edit','Edit / extend deadlines','task'),(8,'task.verify','Verify or revert completed tasks','task'),(9,'task.cancel','Cancel tasks','task'),(10,'time.view','View time logs','time'),(11,'time.correct.approve','Approve time corrections','time'),(12,'delay.view','View delay explanations','delay'),(13,'delay.review','Review delay explanations','delay'),(14,'blocker.view','View blockers','blocker'),(15,'blocker.raise','Raise blockers','blocker'),(16,'blocker.manage','Resolve / assign / escalate blockers','blocker'),(17,'comment.create','Comment on tasks','comment'),(18,'report.view','View reports','report'),(19,'report.export','Export reports','report'),(20,'dashboard.view','View dashboard','dashboard'),(21,'employee.view','View employees','org'),(22,'employee.manage','Create / edit / deactivate employees','org'),(23,'department.manage','Add, edit, delete departments and set heads','org'),(24,'hierarchy.manage','Manage reporting relationships','org'),(25,'role.manage','Manage roles and permissions','admin'),(26,'project.manage','Manage projects','project'),(27,'settings.manage','System settings, calendar, sign-up rules','admin'),(28,'audit.view','View audit log','admin'),(29,'notification.rules.manage','Manage notification and reminder rules','admin');
/*!40000 ALTER TABLE `permissions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `project_heads`
--

DROP TABLE IF EXISTS `project_heads`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `project_heads` (
  `project_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `assigned_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY `fk_phead_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `project_heads`
--

LOCK TABLES `project_heads` WRITE;
/*!40000 ALTER TABLE `project_heads` DISABLE KEYS */;
/*!40000 ALTER TABLE `project_heads` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `project_members`
--

DROP TABLE IF EXISTS `project_members`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `project_members` (
  `project_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  KEY `employee_id` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `project_members`
--

LOCK TABLES `project_members` WRITE;
/*!40000 ALTER TABLE `project_members` DISABLE KEYS */;
/*!40000 ALTER TABLE `project_members` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `project_points`
--

DROP TABLE IF EXISTS `project_points`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `project_points` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `project_id` bigint DEFAULT NULL,
  `title` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `details` text COLLATE utf8mb4_unicode_ci,
  `expected_result` text COLLATE utf8mb4_unicode_ci,
  `position` int DEFAULT NULL,
  `task_id` bigint DEFAULT NULL,
  `created_by_user_id` bigint DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `is_done` tinyint(1) DEFAULT '0',
  UNIQUE KEY `task_id` (`task_id`),
  KEY `created_by_user_id` (`created_by_user_id`),
  KEY `ix_point_project` (`project_id`,`position`),
  KEY `ix_project_points_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `project_points`
--

LOCK TABLES `project_points` WRITE;
/*!40000 ALTER TABLE `project_points` DISABLE KEYS */;
/*!40000 ALTER TABLE `project_points` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `project_qa_members`
--

DROP TABLE IF EXISTS `project_qa_members`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `project_qa_members` (
  `project_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `assigned_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY `fk_pqa_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `project_qa_members`
--

LOCK TABLES `project_qa_members` WRITE;
/*!40000 ALTER TABLE `project_qa_members` DISABLE KEYS */;
/*!40000 ALTER TABLE `project_qa_members` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `projects`
--

DROP TABLE IF EXISTS `projects`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `projects` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `code` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `department_id` bigint DEFAULT NULL,
  `owner_employee_id` bigint DEFAULT NULL,
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `starts_on` date DEFAULT NULL,
  `ends_on` date DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `expected_result` text COLLATE utf8mb4_unicode_ci,
  `head_employee_id` bigint DEFAULT NULL,
  `completed_at` datetime(6) DEFAULT NULL,
  `reviewed_by_user_id` bigint DEFAULT NULL,
  `review_note` text COLLATE utf8mb4_unicode_ci,
  `qa_employee_id` bigint DEFAULT NULL,
  `assignee_id` bigint DEFAULT NULL,
  `progress_pct` smallint DEFAULT '0',
  `company_id` bigint DEFAULT '1',
  `sub_head_employee_id` bigint DEFAULT NULL,
  `head_reviewed_at` datetime DEFAULT NULL,
  `head_reviewed_by_user_id` bigint DEFAULT NULL,
  `head_review_note` text COLLATE utf8mb4_unicode_ci,
  `priority` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT 'medium',
  `special_note` text COLLATE utf8mb4_unicode_ci,
  `deadline_pending` tinyint(1) DEFAULT '0',
  UNIQUE KEY `code` (`code`),
  KEY `department_id` (`department_id`),
  KEY `owner_employee_id` (`owner_employee_id`),
  KEY `fk_project_head` (`head_employee_id`),
  KEY `fk_project_reviewer` (`reviewed_by_user_id`),
  KEY `fk_project_qa` (`qa_employee_id`),
  KEY `fk_project_assignee` (`assignee_id`),
  KEY `fk_proj_company` (`company_id`),
  KEY `fk_proj_subhead` (`sub_head_employee_id`),
  KEY `fk_proj_head_rev_user` (`head_reviewed_by_user_id`),
  KEY `ix_projects_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `projects`
--

LOCK TABLES `projects` WRITE;
/*!40000 ALTER TABLE `projects` DISABLE KEYS */;
/*!40000 ALTER TABLE `projects` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `refresh_tokens`
--

DROP TABLE IF EXISTS `refresh_tokens`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `refresh_tokens` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint DEFAULT NULL,
  `family_id` varchar(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `token_hash` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `expires_at` datetime(6) DEFAULT NULL,
  `revoked_at` datetime(6) DEFAULT NULL,
  `replaced_by_id` bigint DEFAULT NULL,
  `ip` varchar(64) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `user_agent` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `token_hash` (`token_hash`),
  KEY `ix_refresh_family` (`family_id`),
  KEY `ix_refresh_user` (`user_id`),
  KEY `ix_refresh_tokens_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `refresh_tokens`
--

LOCK TABLES `refresh_tokens` WRITE;
/*!40000 ALTER TABLE `refresh_tokens` DISABLE KEYS */;
/*!40000 ALTER TABLE `refresh_tokens` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `reminder_log`
--

DROP TABLE IF EXISTS `reminder_log`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `reminder_log` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `rule_id` bigint DEFAULT NULL,
  `deadline_version` int DEFAULT NULL,
  `assignee_id` bigint DEFAULT NULL,
  `fired_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `uq_reminder_once` (`task_id`,`rule_id`,`deadline_version`,`assignee_id`),
  KEY `assignee_id` (`assignee_id`),
  KEY `rule_id` (`rule_id`),
  KEY `ix_reminder_log_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `reminder_log`
--

LOCK TABLES `reminder_log` WRITE;
/*!40000 ALTER TABLE `reminder_log` DISABLE KEYS */;
/*!40000 ALTER TABLE `reminder_log` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `reminder_rules`
--

DROP TABLE IF EXISTS `reminder_rules`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `reminder_rules` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `code` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `kind` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `minutes` int DEFAULT NULL,
  `working_days` int DEFAULT NULL,
  `event_type` varchar(60) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `statuses` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `enabled` tinyint(1) DEFAULT NULL,
  `sort_order` int DEFAULT NULL,
  UNIQUE KEY `code` (`code`),
  KEY `ix_reminder_rules_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `reminder_rules`
--

LOCK TABLES `reminder_rules` WRITE;
/*!40000 ALTER TABLE `reminder_rules` DISABLE KEYS */;
INSERT INTO `reminder_rules` VALUES (1,'before_24h','before',1440,0,'TASK_REMINDER_24H','assigned,acknowledged,in_progress,blocked,reopened',1,10),(2,'before_3h','before',180,0,'TASK_REMINDER_3H','assigned,acknowledged,in_progress,blocked,reopened',1,15),(3,'before_2h','before',120,0,'TASK_REMINDER_2H','assigned,acknowledged,in_progress,blocked,reopened',1,20),(4,'at_due','at_due',0,0,'TASK_OVERDUE','assigned,acknowledged,in_progress,blocked,reopened',1,30),(5,'after_1d','after_working_days',0,1,'TASK_ESCALATION_1','assigned,acknowledged,in_progress,blocked,reopened',1,40),(6,'after_3d','after_working_days',0,3,'TASK_ESCALATION_2','assigned,acknowledged,in_progress,blocked,reopened',1,50),(7,'after_7d','after_working_days',0,7,'TASK_ESCALATION_3','assigned,acknowledged,in_progress,blocked,reopened',1,60);
/*!40000 ALTER TABLE `reminder_rules` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `reporting_relationships`
--

DROP TABLE IF EXISTS `reporting_relationships`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `reporting_relationships` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `employee_id` bigint DEFAULT NULL,
  `reports_to_id` bigint DEFAULT NULL,
  `relation_type` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `effective_from` datetime(6) DEFAULT NULL,
  `effective_to` datetime(6) DEFAULT NULL,
  `created_by` bigint DEFAULT NULL,
  `active_flag` int GENERATED ALWAYS AS ((case when (`effective_to` is null) then 1 end)) STORED,
  UNIQUE KEY `uq_rr_one_active` (`employee_id`,`relation_type`,`active_flag`),
  KEY `created_by` (`created_by`),
  KEY `ix_rr_boss` (`reports_to_id`,`effective_to`),
  KEY `ix_rr_emp` (`employee_id`,`effective_to`),
  KEY `ix_reporting_relationships_id` (`id`),
  CONSTRAINT `ck_rr_not_self` CHECK ((`employee_id` <> `reports_to_id`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `reporting_relationships`
--

LOCK TABLES `reporting_relationships` WRITE;
/*!40000 ALTER TABLE `reporting_relationships` DISABLE KEYS */;
/*!40000 ALTER TABLE `reporting_relationships` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `role_invites`
--

DROP TABLE IF EXISTS `role_invites`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `role_invites` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `email` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `role_id` bigint DEFAULT NULL,
  `post_name` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_by` bigint DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `claimed_user_id` bigint DEFAULT NULL,
  `claimed_at` datetime(6) DEFAULT NULL,
  `company_id` bigint DEFAULT NULL,
  `department_id` bigint DEFAULT NULL,
  `position_id` bigint DEFAULT NULL,
  `reports_to_employee_id` bigint DEFAULT NULL,
  UNIQUE KEY `email` (`email`),
  KEY `claimed_user_id` (`claimed_user_id`),
  KEY `created_by` (`created_by`),
  KEY `role_id` (`role_id`),
  KEY `fk_inv_company` (`company_id`),
  KEY `fk_role_invites_dept` (`department_id`),
  KEY `fk_inv_position` (`position_id`),
  KEY `fk_inv_reports_to` (`reports_to_employee_id`),
  KEY `ix_role_invites_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `role_invites`
--

LOCK TABLES `role_invites` WRITE;
/*!40000 ALTER TABLE `role_invites` DISABLE KEYS */;
/*!40000 ALTER TABLE `role_invites` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `role_permissions`
--

DROP TABLE IF EXISTS `role_permissions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `role_permissions` (
  `role_id` bigint DEFAULT NULL,
  `permission_id` bigint DEFAULT NULL,
  `scope` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  KEY `permission_id` (`permission_id`),
  CONSTRAINT `ck_rp_scope` CHECK ((`scope` in (_utf8mb4'self',_utf8mb4'team',_utf8mb4'department',_utf8mb4'organization')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `role_permissions`
--

LOCK TABLES `role_permissions` WRITE;
/*!40000 ALTER TABLE `role_permissions` DISABLE KEYS */;
INSERT INTO `role_permissions` VALUES (9,27,'organization'),(9,25,'organization'),(9,29,'organization'),(9,21,'organization'),(9,22,'organization'),(9,23,'organization'),(9,24,'organization'),(9,28,'organization'),(9,20,'self'),(8,1,'organization'),(8,2,'organization'),(8,3,'organization'),(8,4,'organization'),(8,5,'organization'),(8,6,'organization'),(8,7,'organization'),(8,8,'organization'),(8,9,'organization'),(8,10,'organization'),(8,11,'organization'),(8,12,'organization'),(8,13,'organization'),(8,14,'organization'),(8,15,'organization'),(8,16,'organization'),(8,17,'organization'),(8,18,'organization'),(8,19,'organization'),(8,20,'organization'),(8,21,'organization'),(8,22,'organization'),(8,23,'organization'),(8,24,'organization'),(8,25,'organization'),(8,26,'organization'),(8,27,'organization'),(8,28,'organization'),(8,29,'organization'),(10,1,'organization'),(10,2,'organization'),(10,3,'organization'),(10,4,'organization'),(10,5,'organization'),(10,6,'organization'),(10,7,'organization'),(10,8,'organization'),(10,9,'organization'),(10,10,'organization'),(10,11,'organization'),(10,12,'organization'),(10,13,'organization'),(10,14,'organization'),(10,15,'organization'),(10,16,'organization'),(10,17,'organization'),(10,18,'organization'),(10,19,'organization'),(10,20,'organization'),(10,21,'organization'),(10,22,'organization'),(10,23,'organization'),(10,24,'organization'),(10,26,'organization'),(11,1,'organization'),(11,2,'team'),(11,3,'team'),(11,5,'team'),(11,6,'team'),(11,7,'team'),(11,8,'team'),(11,10,'organization'),(11,11,'team'),(11,12,'organization'),(11,13,'team'),(11,14,'organization'),(11,15,'team'),(11,16,'team'),(11,17,'team'),(11,18,'organization'),(11,19,'organization'),(11,20,'organization'),(11,21,'team'),(11,26,'team'),(11,22,'organization'),(11,23,'organization'),(11,24,'team'),(11,4,'team'),(11,9,'team'),(12,1,'department'),(12,2,'department'),(12,3,'department'),(12,5,'department'),(12,6,'department'),(12,7,'department'),(12,8,'department'),(12,10,'department'),(12,11,'department'),(12,12,'department'),(12,13,'department'),(12,14,'department'),(12,15,'department'),(12,16,'department'),(12,17,'department'),(12,18,'department'),(12,19,'department'),(12,20,'department'),(12,21,'department'),(12,26,'department'),(7,1,'department'),(7,2,'department'),(7,3,'department'),(7,5,'department'),(7,6,'department'),(7,7,'department'),(7,8,'department'),(7,10,'department'),(7,11,'department'),(7,12,'department'),(7,13,'department'),(7,14,'department'),(7,15,'department'),(7,16,'department'),(7,17,'department'),(7,18,'department'),(7,19,'department'),(7,20,'department'),(7,21,'department'),(7,26,'department'),(13,1,'self'),(13,10,'self'),(13,12,'self'),(13,14,'self'),(13,15,'self'),(13,17,'self'),(13,18,'self'),(13,19,'self'),(13,20,'self'),(13,21,'self');
/*!40000 ALTER TABLE `role_permissions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `roles`
--

DROP TABLE IF EXISTS `roles`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `roles` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `code` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `name` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `rank` smallint DEFAULT NULL,
  `is_system` tinyint(1) DEFAULT NULL,
  `description` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  UNIQUE KEY `code` (`code`),
  KEY `ix_roles_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=14 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `roles`
--

LOCK TABLES `roles` WRITE;
/*!40000 ALTER TABLE `roles` DISABLE KEYS */;
INSERT INTO `roles` VALUES (7,'sub_head','Department SubHead',40,1,'Assists department head, supervises department work'),(8,'owner','Owner',120,1,'Highest business and system authority, full system access and all admin capabilities'),(9,'admin','Admin',110,1,'System administrator: organization setup only, no task authority'),(10,'ceo','CEO',90,1,'Senior management, organization-wide visibility'),(11,'manager','Manager',70,1,'Supervises employees and department heads'),(12,'department_head','Department Head',50,1,'Runs a department'),(13,'employee','Employee',10,1,'Works on assigned tasks');
/*!40000 ALTER TABLE `roles` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `system_settings`
--

DROP TABLE IF EXISTS `system_settings`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `system_settings` (
  `key` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `value` json DEFAULT NULL,
  `updated_by` bigint DEFAULT NULL,
  `updated_at` datetime(6) DEFAULT NULL,
  KEY `updated_by` (`updated_by`),
  KEY `ix_system_settings_key` (`key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `system_settings`
--

LOCK TABLES `system_settings` WRITE;
/*!40000 ALTER TABLE `system_settings` DISABLE KEYS */;
INSERT INTO `system_settings` VALUES ('rbac_seed_version','15',NULL,'2026-12-02 10:16:46.047448'),('notification_rules_version','9',NULL,'2026-12-02 10:16:46.066855');
/*!40000 ALTER TABLE `system_settings` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_assignments`
--

DROP TABLE IF EXISTS `task_assignments`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_assignments` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `assignee_id` bigint DEFAULT NULL,
  `assigned_by_id` bigint DEFAULT NULL,
  `assigned_at` datetime(6) DEFAULT NULL,
  `unassigned_at` datetime(6) DEFAULT NULL,
  `reason` text COLLATE utf8mb4_unicode_ci,
  KEY `assigned_by_id` (`assigned_by_id`),
  KEY `ix_ta_assignee` (`assignee_id`,`unassigned_at`),
  KEY `ix_ta_task` (`task_id`),
  KEY `ix_task_assignments_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_assignments`
--

LOCK TABLES `task_assignments` WRITE;
/*!40000 ALTER TABLE `task_assignments` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_assignments` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_attachments`
--

DROP TABLE IF EXISTS `task_attachments`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_attachments` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `uploaded_by_user_id` bigint DEFAULT NULL,
  `original_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `stored_key` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `mime_type` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `size_bytes` int DEFAULT NULL,
  `sha256` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `stored_key` (`stored_key`),
  KEY `uploaded_by_user_id` (`uploaded_by_user_id`),
  KEY `ix_att_task` (`task_id`),
  KEY `ix_task_attachments_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_attachments`
--

LOCK TABLES `task_attachments` WRITE;
/*!40000 ALTER TABLE `task_attachments` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_attachments` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_blocker_events`
--

DROP TABLE IF EXISTS `task_blocker_events`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_blocker_events` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `blocker_id` bigint DEFAULT NULL,
  `actor_user_id` bigint DEFAULT NULL,
  `event` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `from_status` varchar(15) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `to_status` varchar(15) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `note` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `actor_user_id` (`actor_user_id`),
  KEY `ix_blke_blocker` (`blocker_id`,`created_at`),
  KEY `ix_task_blocker_events_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_blocker_events`
--

LOCK TABLES `task_blocker_events` WRITE;
/*!40000 ALTER TABLE `task_blocker_events` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_blocker_events` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_blockers`
--

DROP TABLE IF EXISTS `task_blockers`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_blockers` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `raised_by_user_id` bigint DEFAULT NULL,
  `blocker_type` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `title` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `description` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `impact` text COLLATE utf8mb4_unicode_ci,
  `blocks_work` tinyint(1) DEFAULT NULL,
  `expected_resolution` text COLLATE utf8mb4_unicode_ci,
  `status` varchar(15) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `owner_user_id` bigint DEFAULT NULL,
  `attachment_id` bigint DEFAULT NULL,
  `opened_at` datetime(6) DEFAULT NULL,
  `acknowledged_at` datetime(6) DEFAULT NULL,
  `resolved_at` datetime(6) DEFAULT NULL,
  `closed_at` datetime(6) DEFAULT NULL,
  `resolution_note` text COLLATE utf8mb4_unicode_ci,
  `escalated_to_leadership` tinyint(1) DEFAULT '0',
  KEY `attachment_id` (`attachment_id`),
  KEY `owner_user_id` (`owner_user_id`),
  KEY `raised_by_user_id` (`raised_by_user_id`),
  KEY `ix_blk_status` (`status`,`opened_at`),
  KEY `ix_blk_task` (`task_id`,`status`),
  KEY `ix_task_blockers_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_blockers`
--

LOCK TABLES `task_blockers` WRITE;
/*!40000 ALTER TABLE `task_blockers` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_blockers` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_categories`
--

DROP TABLE IF EXISTS `task_categories`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_categories` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT NULL,
  UNIQUE KEY `name` (`name`),
  KEY `ix_task_categories_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_categories`
--

LOCK TABLES `task_categories` WRITE;
/*!40000 ALTER TABLE `task_categories` DISABLE KEYS */;
INSERT INTO `task_categories` VALUES (1,'Development',1),(2,'Bug fix',1),(3,'Design',1),(4,'Documentation',1),(5,'Marketing',1),(6,'HR',1),(7,'Sales',1),(8,'Support',1),(9,'Accounts',1),(10,'General',1);
/*!40000 ALTER TABLE `task_categories` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_comments`
--

DROP TABLE IF EXISTS `task_comments`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_comments` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `author_user_id` bigint DEFAULT NULL,
  `parent_id` bigint DEFAULT NULL,
  `kind` varchar(15) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `body` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `attachment_id` bigint DEFAULT NULL,
  `edited_at` datetime(6) DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `attachment_id` (`attachment_id`),
  KEY `author_user_id` (`author_user_id`),
  KEY `parent_id` (`parent_id`),
  KEY `ix_cmt_task` (`task_id`,`created_at`),
  KEY `ix_task_comments_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_comments`
--

LOCK TABLES `task_comments` WRITE;
/*!40000 ALTER TABLE `task_comments` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_comments` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_completion_assurances`
--

DROP TABLE IF EXISTS `task_completion_assurances`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_completion_assurances` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `attempt_no` int DEFAULT NULL,
  `summary` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `tested` tinyint(1) DEFAULT NULL,
  `test_notes` text COLLATE utf8mb4_unicode_ci,
  `evidence_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `no_time_reason` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `uq_tca_attempt` (`task_id`,`attempt_no`),
  KEY `employee_id` (`employee_id`),
  KEY `ix_task_completion_assurances_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_completion_assurances`
--

LOCK TABLES `task_completion_assurances` WRITE;
/*!40000 ALTER TABLE `task_completion_assurances` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_completion_assurances` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_deadline_history`
--

DROP TABLE IF EXISTS `task_deadline_history`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_deadline_history` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `deadline_version` int DEFAULT NULL,
  `previous_due_at` datetime(6) DEFAULT NULL,
  `new_due_at` datetime(6) DEFAULT NULL,
  `changed_by_user_id` bigint DEFAULT NULL,
  `change_type` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reason` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  `was_overdue` tinyint(1) DEFAULT '0',
  `delay_reason_id` bigint DEFAULT NULL,
  UNIQUE KEY `uq_tdh_version` (`task_id`,`deadline_version`),
  KEY `changed_by_user_id` (`changed_by_user_id`),
  KEY `fk_tdh_delay_reason` (`delay_reason_id`),
  KEY `ix_task_deadline_history_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_deadline_history`
--

LOCK TABLES `task_deadline_history` WRITE;
/*!40000 ALTER TABLE `task_deadline_history` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_deadline_history` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_delay_reasons`
--

DROP TABLE IF EXISTS `task_delay_reasons`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_delay_reasons` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `deadline_version` int DEFAULT NULL,
  `kind` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reason` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `progress_pct` smallint DEFAULT NULL,
  `work_completed` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `remaining_work` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `blockers_text` text COLLATE utf8mb4_unicode_ci,
  `expected_completion_at` datetime(6) DEFAULT NULL,
  `attachment_id` bigint DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `attachment_id` (`attachment_id`),
  KEY `employee_id` (`employee_id`),
  KEY `ix_dr_task` (`task_id`,`created_at`),
  KEY `ix_task_delay_reasons_id` (`id`),
  CONSTRAINT `ck_dr_progress` CHECK ((`progress_pct` between 0 and 100))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_delay_reasons`
--

LOCK TABLES `task_delay_reasons` WRITE;
/*!40000 ALTER TABLE `task_delay_reasons` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_delay_reasons` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_delay_reviews`
--

DROP TABLE IF EXISTS `task_delay_reviews`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_delay_reviews` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `delay_reason_id` bigint DEFAULT NULL,
  `reviewer_user_id` bigint DEFAULT NULL,
  `decision` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `comment` text COLLATE utf8mb4_unicode_ci,
  `deadline_history_id` bigint DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `deadline_history_id` (`deadline_history_id`),
  KEY `reviewer_user_id` (`reviewer_user_id`),
  KEY `ix_task_delay_reviews_delay_reason_id` (`delay_reason_id`),
  KEY `ix_task_delay_reviews_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_delay_reviews`
--

LOCK TABLES `task_delay_reviews` WRITE;
/*!40000 ALTER TABLE `task_delay_reviews` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_delay_reviews` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_head_ownership`
--

DROP TABLE IF EXISTS `task_head_ownership`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_head_ownership` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `user_id` bigint DEFAULT NULL,
  `note` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `uq_task_head_owner` (`task_id`,`employee_id`),
  KEY `employee_id` (`employee_id`),
  KEY `user_id` (`user_id`),
  KEY `ix_task_head_ownership_task_id` (`task_id`),
  KEY `ix_task_head_ownership_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_head_ownership`
--

LOCK TABLES `task_head_ownership` WRITE;
/*!40000 ALTER TABLE `task_head_ownership` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_head_ownership` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_heads`
--

DROP TABLE IF EXISTS `task_heads`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_heads` (
  `task_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `assigned_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY `fk_thead_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_heads`
--

LOCK TABLES `task_heads` WRITE;
/*!40000 ALTER TABLE `task_heads` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_heads` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_qa_members`
--

DROP TABLE IF EXISTS `task_qa_members`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_qa_members` (
  `task_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `assigned_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY `fk_tqa_emp` (`employee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_qa_members`
--

LOCK TABLES `task_qa_members` WRITE;
/*!40000 ALTER TABLE `task_qa_members` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_qa_members` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_reverts`
--

DROP TABLE IF EXISTS `task_reverts`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_reverts` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `attempt_no` int DEFAULT NULL,
  `reverted_by_user_id` bigint DEFAULT NULL,
  `reason_code` varchar(25) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reason` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `found_by` varchar(60) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `bug_sheet_url` varchar(500) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  KEY `reverted_by_user_id` (`reverted_by_user_id`),
  KEY `ix_task_reverts_task_id` (`task_id`),
  KEY `ix_trv_reason` (`reason_code`,`created_at`),
  KEY `ix_task_reverts_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_reverts`
--

LOCK TABLES `task_reverts` WRITE;
/*!40000 ALTER TABLE `task_reverts` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_reverts` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_status_history`
--

DROP TABLE IF EXISTS `task_status_history`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_status_history` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `from_status` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `to_status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `changed_by_user_id` bigint DEFAULT NULL,
  `reason` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `changed_by_user_id` (`changed_by_user_id`),
  KEY `ix_tsh_task` (`task_id`,`created_at`),
  KEY `ix_task_status_history_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_status_history`
--

LOCK TABLES `task_status_history` WRITE;
/*!40000 ALTER TABLE `task_status_history` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_status_history` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_time_corrections`
--

DROP TABLE IF EXISTS `task_time_corrections`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_time_corrections` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `time_log_id` bigint DEFAULT NULL,
  `kind` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `old_started_at` datetime(6) DEFAULT NULL,
  `old_ended_at` datetime(6) DEFAULT NULL,
  `new_started_at` datetime(6) DEFAULT NULL,
  `new_ended_at` datetime(6) DEFAULT NULL,
  `reason` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `status` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `requested_by_user_id` bigint DEFAULT NULL,
  `decided_by_user_id` bigint DEFAULT NULL,
  `decided_at` datetime(6) DEFAULT NULL,
  `decision_note` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `decided_by_user_id` (`decided_by_user_id`),
  KEY `requested_by_user_id` (`requested_by_user_id`),
  KEY `task_id` (`task_id`),
  KEY `time_log_id` (`time_log_id`),
  KEY `ix_tc_emp` (`employee_id`),
  KEY `ix_tc_status` (`status`,`created_at`),
  KEY `ix_task_time_corrections_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_time_corrections`
--

LOCK TABLES `task_time_corrections` WRITE;
/*!40000 ALTER TABLE `task_time_corrections` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_time_corrections` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_time_logs`
--

DROP TABLE IF EXISTS `task_time_logs`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_time_logs` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `employee_id` bigint DEFAULT NULL,
  `started_at` datetime(6) DEFAULT NULL,
  `ended_at` datetime(6) DEFAULT NULL,
  `duration_seconds` int DEFAULT NULL,
  `source` varchar(15) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `end_reason` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `confirmed` tinyint(1) DEFAULT NULL,
  `continuous_since` datetime(6) DEFAULT NULL,
  `last_heartbeat_at` datetime(6) DEFAULT NULL,
  `note` text COLLATE utf8mb4_unicode_ci,
  `created_by_user_id` bigint DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `active_employee_key` bigint GENERATED ALWAYS AS ((case when ((`ended_at` is null) and (`status` = _utf8mb4'approved')) then `employee_id` end)) STORED,
  `project_id` bigint DEFAULT NULL,
  `work_date` date DEFAULT NULL,
  UNIQUE KEY `uq_tl_one_active` (`active_employee_key`),
  KEY `created_by_user_id` (`created_by_user_id`),
  KEY `ix_tl_emp` (`employee_id`,`started_at`),
  KEY `ix_tl_task` (`task_id`),
  KEY `ix_tl_project` (`project_id`),
  KEY `ix_tl_emp_date` (`employee_id`,`work_date`),
  KEY `ix_task_time_logs_id` (`id`),
  CONSTRAINT `ck_tl_range` CHECK (((`ended_at` is null) or (`ended_at` >= `started_at`)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_time_logs`
--

LOCK TABLES `task_time_logs` WRITE;
/*!40000 ALTER TABLE `task_time_logs` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_time_logs` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_types`
--

DROP TABLE IF EXISTS `task_types`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_types` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(80) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `requires_review` tinyint(1) DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT NULL,
  UNIQUE KEY `name` (`name`),
  KEY `ix_task_types_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_types`
--

LOCK TABLES `task_types` WRITE;
/*!40000 ALTER TABLE `task_types` DISABLE KEYS */;
INSERT INTO `task_types` VALUES (1,'Task',0,1),(2,'Feature',0,1),(3,'Bug',0,1),(4,'Research',0,1),(5,'Review',1,1);
/*!40000 ALTER TABLE `task_types` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_updates`
--

DROP TABLE IF EXISTS `task_updates`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_updates` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `author_user_id` bigint DEFAULT NULL,
  `progress_pct` smallint DEFAULT NULL,
  `note` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `author_user_id` (`author_user_id`),
  KEY `ix_tu_task` (`task_id`,`created_at`),
  KEY `ix_task_updates_id` (`id`),
  CONSTRAINT `ck_tu_progress` CHECK ((`progress_pct` between 0 and 100))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_updates`
--

LOCK TABLES `task_updates` WRITE;
/*!40000 ALTER TABLE `task_updates` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_updates` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `task_verifications`
--

DROP TABLE IF EXISTS `task_verifications`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `task_verifications` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_id` bigint DEFAULT NULL,
  `attempt_no` int DEFAULT NULL,
  `verified_by_user_id` bigint DEFAULT NULL,
  `note` text COLLATE utf8mb4_unicode_ci,
  `created_at` datetime(6) DEFAULT NULL,
  KEY `verified_by_user_id` (`verified_by_user_id`),
  KEY `ix_task_verifications_task_id` (`task_id`),
  KEY `ix_task_verifications_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `task_verifications`
--

LOCK TABLES `task_verifications` WRITE;
/*!40000 ALTER TABLE `task_verifications` DISABLE KEYS */;
/*!40000 ALTER TABLE `task_verifications` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `tasks`
--

DROP TABLE IF EXISTS `tasks`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `tasks` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `task_no` varchar(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `title` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `description` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `instructions` text COLLATE utf8mb4_unicode_ci,
  `project_id` bigint DEFAULT NULL,
  `department_id` bigint DEFAULT NULL,
  `category_id` bigint DEFAULT NULL,
  `type_id` bigint DEFAULT NULL,
  `assignee_id` bigint DEFAULT NULL,
  `assigned_by_id` bigint DEFAULT NULL,
  `priority` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `priority_rank` smallint DEFAULT NULL,
  `status` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `assigned_at` datetime(6) DEFAULT NULL,
  `start_date` date DEFAULT NULL,
  `original_due_at` datetime DEFAULT NULL,
  `due_at` datetime DEFAULT NULL,
  `deadline_version` int DEFAULT NULL,
  `extension_count` int DEFAULT NULL,
  `estimated_seconds` int DEFAULT NULL,
  `progress_pct` smallint DEFAULT NULL,
  `requires_review` tinyint(1) DEFAULT NULL,
  `acknowledged_at` datetime(6) DEFAULT NULL,
  `first_started_at` datetime(6) DEFAULT NULL,
  `completed_at` datetime(6) DEFAULT NULL,
  `cancelled_at` datetime(6) DEFAULT NULL,
  `cancel_reason` text COLLATE utf8mb4_unicode_ci,
  `version` int DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `updated_at` datetime(6) DEFAULT NULL,
  `submitted_at` datetime(6) DEFAULT NULL,
  `verified_at` datetime(6) DEFAULT NULL,
  `verified_by_user_id` bigint DEFAULT NULL,
  `revert_count` int DEFAULT NULL,
  `status_before_block` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `review_stage` varchar(12) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `head_employee_id` bigint DEFAULT NULL,
  `qa_employee_id` bigint DEFAULT NULL,
  `company_id` bigint DEFAULT '1',
  `sub_head_employee_id` bigint DEFAULT NULL,
  `deadline_pending` tinyint(1) DEFAULT '0',
  UNIQUE KEY `task_no` (`task_no`),
  KEY `category_id` (`category_id`),
  KEY `type_id` (`type_id`),
  KEY `ix_task_assignee` (`assignee_id`,`status`,`due_at`),
  KEY `ix_task_assigner` (`assigned_by_id`),
  KEY `ix_task_dept` (`department_id`,`status`,`due_at`),
  KEY `ix_task_project` (`project_id`),
  KEY `ix_task_status_due` (`status`,`due_at`),
  KEY `fk_tasks_verified_by` (`verified_by_user_id`),
  KEY `fk_task_head` (`head_employee_id`),
  KEY `fk_task_qa` (`qa_employee_id`),
  KEY `fk_task_company` (`company_id`),
  KEY `fk_task_subhead` (`sub_head_employee_id`),
  KEY `ix_tasks_id` (`id`),
  CONSTRAINT `ck_task_estimate` CHECK ((`estimated_seconds` > 0)),
  CONSTRAINT `ck_task_priority` CHECK ((`priority` in (_utf8mb4'critical',_utf8mb4'high',_utf8mb4'medium',_utf8mb4'low'))),
  CONSTRAINT `ck_task_progress` CHECK ((`progress_pct` between 0 and 100)),
  CONSTRAINT `ck_task_status` CHECK ((`status` in (_utf8mb4'assigned',_utf8mb4'acknowledged',_utf8mb4'in_progress',_utf8mb4'on_hold',_utf8mb4'blocked',_utf8mb4'under_review',_utf8mb4'completed',_utf8mb4'reopened',_utf8mb4'cancelled')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tasks`
--

LOCK TABLES `tasks` WRITE;
/*!40000 ALTER TABLE `tasks` DISABLE KEYS */;
/*!40000 ALTER TABLE `tasks` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `timer_checkins`
--

DROP TABLE IF EXISTS `timer_checkins`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `timer_checkins` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `time_log_id` bigint DEFAULT NULL,
  `kind` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `responded_at` datetime(6) DEFAULT NULL,
  `response` varchar(10) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `note` text COLLATE utf8mb4_unicode_ci,
  UNIQUE KEY `uq_checkin` (`time_log_id`,`kind`),
  KEY `ix_timer_checkins_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `timer_checkins`
--

LOCK TABLES `timer_checkins` WRITE;
/*!40000 ALTER TABLE `timer_checkins` DISABLE KEYS */;
/*!40000 ALTER TABLE `timer_checkins` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `user_roles`
--

DROP TABLE IF EXISTS `user_roles`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `user_roles` (
  `user_id` bigint DEFAULT NULL,
  `role_id` bigint DEFAULT NULL,
  `granted_by` bigint DEFAULT NULL,
  `granted_at` datetime(6) DEFAULT NULL,
  KEY `granted_by` (`granted_by`),
  KEY `ix_user_roles_role` (`role_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `user_roles`
--

LOCK TABLES `user_roles` WRITE;
/*!40000 ALTER TABLE `user_roles` DISABLE KEYS */;
/*!40000 ALTER TABLE `user_roles` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `users`
--

DROP TABLE IF EXISTS `users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `users` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `email` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `password_hash` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT NULL,
  `must_change_password` tinyint(1) DEFAULT NULL,
  `token_version` int DEFAULT NULL,
  `failed_logins` int DEFAULT NULL,
  `locked_until` datetime(6) DEFAULT NULL,
  `last_login_at` datetime(6) DEFAULT NULL,
  `timezone` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(6) DEFAULT NULL,
  `updated_at` datetime(6) DEFAULT NULL,
  UNIQUE KEY `email` (`email`),
  KEY `ix_users_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `users`
--

LOCK TABLES `users` WRITE;
/*!40000 ALTER TABLE `users` DISABLE KEYS */;
/*!40000 ALTER TABLE `users` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `voice_notes`
--

DROP TABLE IF EXISTS `voice_notes`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `voice_notes` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `company_id` bigint DEFAULT NULL,
  `task_id` bigint DEFAULT NULL,
  `project_id` bigint DEFAULT NULL,
  `purpose` varchar(30) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'description',
  `uploaded_by_user_id` bigint DEFAULT NULL,
  `original_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `stored_key` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `mime_type` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `size_bytes` int DEFAULT NULL,
  `duration_seconds` int DEFAULT NULL,
  `sha256` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime DEFAULT NULL,
  UNIQUE KEY `stored_key` (`stored_key`),
  KEY `company_id` (`company_id`),
  KEY `ix_vn_task` (`task_id`),
  KEY `ix_vn_project` (`project_id`),
  KEY `ix_vn_uploader` (`uploaded_by_user_id`),
  KEY `ix_voice_notes_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `voice_notes`
--

LOCK TABLES `voice_notes` WRITE;
/*!40000 ALTER TABLE `voice_notes` DISABLE KEYS */;
/*!40000 ALTER TABLE `voice_notes` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `work_calendar_rules`
--

DROP TABLE IF EXISTS `work_calendar_rules`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `work_calendar_rules` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `weekday` smallint DEFAULT NULL,
  `nth_in_month` smallint DEFAULT NULL,
  `is_working` tinyint(1) DEFAULT NULL,
  `starts_at` time DEFAULT NULL,
  `ends_at` time DEFAULT NULL,
  `break_starts_at` time DEFAULT NULL,
  `break_ends_at` time DEFAULT NULL,
  `effective_from` date DEFAULT NULL,
  `effective_to` date DEFAULT NULL,
  KEY `ix_wcr_weekday` (`weekday`),
  KEY `ix_work_calendar_rules_id` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `work_calendar_rules`
--

LOCK TABLES `work_calendar_rules` WRITE;
/*!40000 ALTER TABLE `work_calendar_rules` DISABLE KEYS */;
INSERT INTO `work_calendar_rules` VALUES (1,0,NULL,1,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(2,1,NULL,1,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(3,2,NULL,1,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(4,3,NULL,1,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(5,4,NULL,1,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(6,5,NULL,1,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(7,6,NULL,0,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(8,5,2,0,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL),(9,5,4,0,'09:30:00','18:30:00','13:30:00','14:00:00','2000-01-01',NULL);
/*!40000 ALTER TABLE `work_calendar_rules` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-02 15:46:46
