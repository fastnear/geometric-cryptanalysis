use serde::{Deserialize, Serialize};
use std::fmt;

/// Message categories for contextual testing
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "UPPERCASE")]
pub enum MessageCategory {
    Payment,
    Transfer,
    Auth,
    Contract,
    Vote,
    Claim,
    Revoke,
    Delegate,
}

impl MessageCategory {
    /// All 8 categories in order
    pub fn all() -> [MessageCategory; 8] {
        [
            MessageCategory::Payment,
            MessageCategory::Transfer,
            MessageCategory::Auth,
            MessageCategory::Contract,
            MessageCategory::Vote,
            MessageCategory::Claim,
            MessageCategory::Revoke,
            MessageCategory::Delegate,
        ]
    }

    /// Get category by index (0-7)
    pub fn from_index(idx: usize) -> Self {
        Self::all()[idx % 8]
    }

    /// Get message string for this category
    pub fn message_string(&self, key_id: usize) -> String {
        match self {
            MessageCategory::Payment => format!("PAYMENT_KEY_{}_AMOUNT_1000", key_id),
            MessageCategory::Transfer => format!("TRANSFER_KEY_{}_TO_ADDR_0x1234", key_id),
            MessageCategory::Auth => format!("AUTH_KEY_{}_SESSION_TOKEN", key_id),
            MessageCategory::Contract => format!("CONTRACT_KEY_{}_DEPLOY_V1", key_id),
            MessageCategory::Vote => format!("VOTE_KEY_{}_PROPOSAL_42", key_id),
            MessageCategory::Claim => format!("CLAIM_KEY_{}_REWARD_500", key_id),
            MessageCategory::Revoke => format!("REVOKE_KEY_{}_CERT_OLD", key_id),
            MessageCategory::Delegate => format!("DELEGATE_KEY_{}_TO_VALIDATOR", key_id),
        }
    }
}

impl fmt::Display for MessageCategory {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            MessageCategory::Payment => write!(f, "PAYMENT"),
            MessageCategory::Transfer => write!(f, "TRANSFER"),
            MessageCategory::Auth => write!(f, "AUTH"),
            MessageCategory::Contract => write!(f, "CONTRACT"),
            MessageCategory::Vote => write!(f, "VOTE"),
            MessageCategory::Claim => write!(f, "CLAIM"),
            MessageCategory::Revoke => write!(f, "REVOKE"),
            MessageCategory::Delegate => write!(f, "DELEGATE"),
        }
    }
}

/// Signature generation mode
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum SignatureMode {
    Real,       // Use k256 crate (authentic secp256k1)
    Simplified, // Use fast modular arithmetic (like Python framework)
}

impl fmt::Display for SignatureMode {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            SignatureMode::Real => write!(f, "real"),
            SignatureMode::Simplified => write!(f, "simplified"),
        }
    }
}

/// ECDSA signature with metadata
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Signature {
    /// R component (hex string with 0x prefix)
    pub r: String,
    /// S component (hex string with 0x prefix)
    pub s: String,
    /// Message hash (hex string with 0x prefix)
    pub h: String,
    /// Key ID (0-indexed)
    pub key_id: usize,
    /// Message ID within this key (0-7)
    pub message_id: usize,
    /// Message category
    pub message_category: MessageCategory,
    /// Generation mode
    pub mode: SignatureMode,
}

impl Signature {
    /// Create new signature with hex-encoded components
    pub fn new(
        r: String,
        s: String,
        h: String,
        key_id: usize,
        message_id: usize,
        message_category: MessageCategory,
        mode: SignatureMode,
    ) -> Self {
        Self {
            r,
            s,
            h,
            key_id,
            message_id,
            message_category,
            mode,
        }
    }

    /// Convert to JSONL string
    pub fn to_jsonl(&self) -> Result<String, serde_json::Error> {
        serde_json::to_string(self)
    }
}

/// Analysis results summary
#[derive(Debug, Serialize, Deserialize)]
pub struct AnalysisSummary {
    /// Total signatures analyzed
    pub n_signatures: usize,
    /// Number of unique keys
    pub n_keys: usize,
    /// Number of unique messages
    pub n_messages: usize,

    /// R-only analysis
    pub r_analysis: ManifoldAnalysis,

    /// S-only analysis
    pub s_analysis: ManifoldAnalysis,

    /// Duplicate r-values (nonce reuse)
    pub duplicate_r: Vec<String>,

    /// Hypercube Hamming histogram for R
    pub hypercube_r: Vec<Vec<usize>>,

    /// Hypercube Hamming histogram for S
    pub hypercube_s: Vec<Vec<usize>>,
}

/// Analysis results for a single manifold (R or S)
#[derive(Debug, Serialize, Deserialize)]
pub struct ManifoldAnalysis {
    /// LOOCV classification accuracy (message fingerprinting test)
    pub classification_accuracy: f64,

    /// Permutation test p-value
    pub p_value: f64,

    /// Within-cluster distance
    pub within_distance: f64,

    /// Between-cluster distance
    pub between_distance: f64,

    /// Within/Between ratio (lower = tighter clusters)
    pub wb_ratio: f64,

    /// Top 16 WHT coefficients (index, order, value)
    pub top_wht: Vec<(usize, u32, f64)>,

    /// WHT order partition (e1, e2, e3)
    pub wht_orders: WhtOrders,
}

/// WHT energy partition by interaction order
#[derive(Debug, Serialize, Deserialize)]
pub struct WhtOrders {
    /// Linear terms (order 1)
    pub e1: f64,
    /// Pairwise terms (order 2)
    pub e2: f64,
    /// Nonlinear terms (order 3+)
    pub e3: f64,
    /// Dominant order: "linear", "correlation", "nonlinear", or "uniform"
    pub dominant: String,
}
