// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {FHE, ebool, euint8, euint64, externalEuint64} from "@fhenixprotocol/cofhe-contracts/FHE.sol";

/// One instance per synthetic round. Only prequalified public terms enter this round.
/// Prices enter as provider-authenticated CoFHE inputs. No payable functions.
contract FeeRoutePrivateComparison {
    address public immutable operator;
    bool public cancelled;
    event ProviderRegistered(address indexed provider, uint8 indexed id);
    event OfferSubmitted(bytes32 indexed round, address indexed provider);
    event RoundClosed(bytes32 indexed round);
    event RoundCancelled(bytes32 indexed round);

    function cancel(bytes32 round) external {
        require(msg.sender == operator, "operator only");
        require(round == roundId && block.timestamp < expiresAt, "stale round");
        require(!closed && !cancelled, "round closed");
        cancelled = true;
        emit RoundCancelled(roundId);
    }
    struct Terms {
        uint32 netPence;
        uint32 receiptDay; // UTC day number, independent of the live round clock
        uint32 validThroughDay;
    }
    bytes32 public immutable roundId;
    address public immutable viewer;
    uint64 public immutable expiresAt;
    mapping(address => uint8) public providerId;
    mapping(address => bytes32) public termsBinding;
    mapping(address => bool) public submitted;
    mapping(uint8 => euint64) private prices;
    bool public closed;
    euint8 private winningId;
    euint64 private winningPrice;

    constructor(address[2] memory providers, address authorisedViewer, uint64 expiry,
                uint32 exerciseDay, uint32 deadlineDay, uint32 billPence, Terms[2] memory terms) {
        require(expiry > block.timestamp && billPence > 0 && deadlineDay >= exerciseDay, "invalid round");
        require(providers[0] != providers[1] && authorisedViewer != address(0), "invalid participants");
        operator = msg.sender;
        viewer = authorisedViewer;
        expiresAt = expiry;
        roundId = keccak256(abi.encode(block.chainid, address(this), expiry, authorisedViewer,
                                       exerciseDay, deadlineDay, billPence, providers, terms));
        for (uint8 i = 0; i < 2; ++i) {
            address provider = providers[i];
            require(provider != address(0) && provider != viewer, "invalid provider");
            Terms memory t = terms[i];
            require(t.netPence == billPence && t.validThroughDay >= exerciseDay &&
                    t.receiptDay >= exerciseDay && t.receiptDay <= deadlineDay, "ineligible terms");
            providerId[provider] = i + 3; // C = 3, D = 4. Lower ID takes ties.
            emit ProviderRegistered(provider, i + 3);
            termsBinding[provider] = keccak256(abi.encode(roundId, provider, t));
        }
    }

    function submit(bytes32 round, bytes32 binding, externalEuint64 encryptedPaise, bytes calldata proof) external {
        require(round == roundId && block.timestamp < expiresAt, "stale round");
        require(!cancelled, "round cancelled");
        uint8 id = providerId[msg.sender];
        require(id != 0, "provider only");
        require(!submitted[msg.sender], "duplicate offer");
        require(binding == termsBinding[msg.sender], "incorrect terms");
        require(!closed, "round closed");
        euint64 price = FHE.asEuint64(encryptedPaise, proof);
        FHE.allowThis(price);
        prices[id] = price;
        submitted[msg.sender] = true;
        emit OfferSubmitted(round, msg.sender);
        uint8 other = id == 3 ? 4 : 3;
        if (euint64.unwrap(prices[other]) != bytes32(0)) {
            ebool firstWins = FHE.lte(prices[3], prices[4]);
            winningPrice = FHE.select(firstWins, prices[3], prices[4]);
            winningId = FHE.select(firstWins, FHE.asEuint8(3), FHE.asEuint8(4));
            FHE.allowThis(winningPrice);
            FHE.allowThis(winningId);
            FHE.allow(winningPrice, viewer);
            FHE.allow(winningId, viewer);
            closed = true;
            emit RoundClosed(roundId);
        }
    }

    function output(bytes32 round) external view returns (euint8, euint64) {
        require(msg.sender == viewer, "viewer only");
        require(round == roundId && block.timestamp < expiresAt, "stale round");
        require(closed, "await both offers");
        return (winningId, winningPrice);
    }
}

